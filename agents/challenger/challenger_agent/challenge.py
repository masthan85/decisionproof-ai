"""Independent challenge of a recommendation.

The challenger does not ask a model whether the answer looks right. It re-derives the result
by a separate route (rational arithmetic straight from the cited source lines), re-runs the
provenance gate, and tests every condition under which another supplier would win. An optional
language-model challenger may add findings, but each must cite evidence that passes the gate.
"""
from __future__ import annotations

import re

import hashlib
import json
from dataclasses import asdict, dataclass, field
from decimal import Decimal
from fractions import Fraction

# The challenger keeps its own word lists; only the shape of a minimum contract length is shared.
from evidence_engine.language import without_minimum_period
from financial_engine.money import fmt, DEMO_RATES_TO_GBP
from decision_engine.decision import Decision
from financial_engine.normalise import SupplierCost
from evidence_engine.types import CATEGORY_LABEL, CostLine
from challenger_agent.reservations import reservation_in


@dataclass
class Finding:
    code: str
    severity: str        # critical | major | minor | info | pass
    title: str
    detail: str
    supplier: str | None = None
    evidence_line_ids: list[int] = field(default_factory=list)
    source: str = "deterministic"

    def to_dict(self):
        return asdict(self)


def criteria_fingerprint(criteria: dict) -> str:
    return hashlib.sha256(json.dumps(criteria, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _rational_term(line: CostLine, term_months: int, base="GBP") -> Fraction | None:
    """Second, independent calculation path using exact fractions using the same approved FX table."""
    if line.basis == "included":
        return Fraction(0)
    if line.amount is None or line.basis in ("unknown", "excluded"):
        return None
    a = Fraction(line.amount) * Fraction(DEMO_RATES_TO_GBP[line.currency]) / Fraction(DEMO_RATES_TO_GBP[base])
    if line.pricing and line.pricing.quantity:
        a *= line.pricing.quantity
    if line.basis == "per_month":
        return a * term_months
    if line.basis == "per_year":
        if line.escalation_pct:
            g = 1 + Fraction(str(line.escalation_pct)) / 100
            full, rem = divmod(term_months, 12)
            return sum(a * g ** y for y in range(full)) + (a * g ** full * Fraction(rem, 12) if rem else 0)
        return a * Fraction(term_months, 12)
    if line.basis == "per_term" and line.term_months and line.term_months != term_months:
        return a * Fraction(term_months, line.term_months)
    return a


def challenge(lines: list[CostLine], costs: dict[str, SupplierCost], decision: Decision, term_months: int,
              approved_criteria_hash: str | None, current_criteria_hash: str | None,
              injection_findings: list[dict], base="GBP") -> list[Finding]:
    f: list[Finding] = []
    by_id = {l.id: l for l in lines}

    # 1. Every figure used in a total must have passed the provenance gate.
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            for lid in comp.line_ids:
                l = by_id.get(lid)
                if l and l.evidence and l.evidence.gate != "passed" and comp.term_amount is not None:
                    f.append(Finding("uncited_figure", "critical", "A figure without verified evidence is in a total",
                                     f"{s} {CATEGORY_LABEL[cat]}: {l.evidence.gate_reason}", s, [lid]))
    # 2. Unknown costs must not be treated as zero.
    for s, sc in costs.items():
        for cat in sc.unknowns:
            if sc.components[cat].term_amount is not None:
                f.append(Finding("unknown_as_zero", "critical", "An unknown cost was counted as a number",
                                 f"{s} {CATEGORY_LABEL[cat]}", s))
    # 3. Independent recalculation (fractions, from source lines) must agree to the penny.
    skipped = set()
    for s, sc in costs.items():
        total = Fraction(0)
        ok = True
        for cat, comp in sc.components.items():
            if comp.term_amount is None:
                continue
            ids = [i for i in comp.line_ids if by_id.get(i) and by_id[i].duplicate_of is None]
            if not ids:
                continue
            v = _rational_term(by_id[ids[0]], term_months, base)
            if v is None:
                skipped.add(s)
                ok = False
                break
            total += v
        for l in lines:
            if l.supplier == s and l.category == "discount" and l.evidence and l.evidence.gate == "passed":
                v = _rational_term(l, term_months, base)
                total += v or 0
        if ok and abs(total - Fraction(sc.known_total)) >= Fraction(1, 200):
            f.append(Finding("recalc_mismatch", "critical", "Independent recalculation disagrees",
                             f"{s}: engine {fmt(sc.known_total)} vs independent {float(total):,.2f}", s))
    if skipped:
        f.append(Finding("recalc_partial", "info", "Some amounts could not be independently reproduced", ", ".join(sorted(skipped))))
    elif not any(x.code == "recalc_mismatch" for x in f):
        f.append(Finding("recalc_ok", "pass", "Totals re-derived independently",
                         "Every known total was recalculated from the cited source lines with exact fractions and matches to the penny."))
    # 4. Headline versus normalised comparisons.
    for h in decision.headline_findings:
        f.append(Finding("misleading_headline", "major", "Headline price is misleading", h))
    # 5. Conditions under which another supplier would win.
    for t in decision.thresholds:
        if t.can_change_winner:
            f.append(Finding("decision_changing_gap", "critical" if t.kind == "unknown" else "major",
                             "This gap could change the winner", t.explanation, t.supplier))
        else:
            f.append(Finding("gap_cannot_change", "info", "Gap checked: cannot change the winner", t.explanation, t.supplier))
    # 6. Estimates, contradictions, duplicates, ambiguous assignments.
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            if comp.kind == "contradictory":
                f.append(Finding("contradiction", "critical", "Conflicting figures", f"{s} {CATEGORY_LABEL[cat]}: {comp.explanation}", s, comp.line_ids))
            if comp.kind == "estimated":
                f.append(Finding("estimate", "minor", "Figure is an estimate", f"{s} {CATEGORY_LABEL[cat]}: {comp.stated}", s, comp.line_ids))
        for n in sc.notes:
            f.append(Finding("normalisation_note", "info", "Normalisation note", f"{s}: {n}", s))
    # 7. Embedded instructions must have had no effect on rules or weights.
    for inj in injection_findings:
        f.append(Finding("embedded_instruction", "major", "Instruction found inside a supplier document",
                         f"“{inj['text'][:160]}” {inj['action']}", inj.get("supplier")))
    if approved_criteria_hash and current_criteria_hash and approved_criteria_hash != current_criteria_hash:
        f.append(Finding("criteria_changed", "critical", "Evaluation criteria changed after approval",
                         "The criteria in use differ from the version the buyer approved."))
    elif approved_criteria_hash:
        f.append(Finding("criteria_locked", "pass", "Approved criteria unchanged",
                         f"Criteria fingerprint {approved_criteria_hash} matches the approved version."))
    # 8. The recommendation must not exist when a critical gap remains.
    if decision.recommended and any(x.severity == "critical" for x in f):
        f.append(Finding("recommendation_blocked", "critical", "Recommendation cannot stand",
                         "A critical finding remains open, so no supplier can be recommended."))
    return f


# ---------------- independent re-reading ----------------
# The challenger does not trust the extraction agent. It re-reads every passage that a counted figure rests on,
# with its own deliberately broad word lists (kept separate from evidence_engine.language on purpose), and
# reports anything that could make the counted figure wrong. A critical finding here blocks verification.

_NEG = re.compile(r"\b(?:not|no longer|excluding|excludes|excluded|except|without|extra|additional|separately|"
                  r"on top|surcharge|plus)\b", re.I)
_HEDGE = re.compile(r"\b(?:between|per (?:user|seat|head|person|licen[cs]e|tb|terabyte|gb|day|hour|site|device|unit)|"
                    r"minimum|min\.|at least|from|starting|up to|maximum|if|subject to|provided|unless|depend\w*|"
                    r"first (?:year|month|\d+)|year one|initially|trial|introductory|thereafter|then|"
                    r"approx\w*|estimate\w*|around|circa|indicative|tbc|tbd|to be)\b", re.I)


_NO_COST = re.compile(r"\bat no (?:extra|additional) (?:cost|charge)s?\b|\bno (?:extra|additional) (?:cost|charge)s?\b|"
                      r"\bwithout (?:extra |additional )?charge\b|\bfree of charge\b", re.I)


_PRONOUN = re.compile(r"^(?:it|this|these|they|that)\b", re.I)
# Sums that describe the supplier rather than a price, unless the sentence also speaks of charging.
_NOT_A_PRICE = re.compile(r"\b(?:liability|indemnity|insurance|insured|turnover|revenue)\b", re.I)
_CHARGE = re.compile(r"\b(?:price[ds]?|fees?|costs?|charge[sd]?|pay\w*|invoice[sd]?|premium)\b", re.I)


def _accounted(amount: Decimal, named: list[str], sentence: str, lines: list[CostLine]) -> bool:
    """A figure is accounted for by a line for a cost the sentence names: the same amount, or a gap already open.

    A matching amount alone is not enough, or an extra charge equal to a counted cost would pass unnoticed.
    """
    for l in lines:
        answers = (l.note or "").startswith("Read as the answer") and sentence in l.evidence.quote
        if (l.category in named or answers) and (l.amount is None or abs(l.amount) == abs(amount)):
            return True
    return False


_EXTRA = re.compile(r"\b(?:additional|further|extra|also appl\w+|on top|surcharge|supplement)\b", re.I)
# A price written with no currency, such as "a further 60,000 is payable" or "60k".
_BARE_FIGURE = re.compile(r"(?<![£$€₹\d.,])\b(?:\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?\s?[kK])\b(?![\d,]|\s?(?:GBP|USD|EUR|INR|"
                          r"users|records|documents|transactions|rows|seats|devices)\b)")
_MONEY_WORD = re.compile(r"\b(?:payable|fees?|charges?|costs?|priced?)\b", re.I)


def _settled(named: list[str], version: int, sc: SupplierCost, lines: list[CostLine]) -> bool:
    """A reservation is no longer open if its cost is already treated as a gap, or a later document priced it."""
    comps = [sc.components.get(c) for c in named]
    if not named or any(c is None for c in comps):
        return False
    return all(comp.term_amount is None
               or any(l.category == cat and l.amount is not None and l.evidence and l.evidence.document_version > version
                      for l in lines)
               for cat, comp in zip(named, comps))


def reread(lines: list[CostLine], costs: dict[str, SupplierCost], passages: dict[str, list[tuple]]) -> list[Finding]:
    """passages: supplier -> [(document name, visible passage text, document version)]."""
    from extraction_agent.extract import categories_in, segments
    from financial_engine.money import find_money, unreadable_amounts

    out: list[Finding] = []
    by_id = {l.id: l for l in lines}
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            if comp.kind not in ("confirmed", "included", "estimated"):
                continue
            for lid in comp.line_ids:
                l = by_id.get(lid)
                if not l or not l.evidence:
                    continue
                quote = l.evidence.quote
                label = CATEGORY_LABEL.get(cat, cat).lower()
                plain = _NO_COST.sub(" ", quote)
                # Independently read the cited words backwards, without extraction rules.
                words = re.findall(r"[a-z]+|[0-9]+|/", quote.lower())
                quantified = False
                terms = l.pricing
                if terms and terms.quantity is not None:
                    quantified = (len(words) >= 5 and words[-5] == "per" and words[-3] == "for"
                                  and words[-2] == str(terms.quantity)
                                  and words[-4] == terms.unit
                                  and (words[-1] == terms.unit if terms.quantity == 1 else words[-1].removesuffix("es") == terms.unit or words[-1].removesuffix("s") == terms.unit)
                                  and bool(terms.quantity_source) and terms.quantity_source in quote and terms.quantity > 0)
                rate = any(w in ("per", "/") and words[i+1] not in ("year","annum","month","yr","mo")
                           for i,w in enumerate(words[:-1]))
                if ((rate or (terms and terms.quantity)) and not quantified
                        or {"each","phase","wave","stage","conditionally","contingent","deposit","retainer","advance","budgetary","starting","approximate","provisional","typically","roughly"} & set(words)):
                    out.append(Finding("scope_mismatch", "critical", "Unverified commercial scope",
                                       f"Check quantity and coverage for {label}.", s, [lid], "source review"))
                if comp.kind == "included" and _NEG.search(plain):
                    out.append(Finding("inclusion_challenged", "critical", "Counted as included, but the wording may say otherwise",
                                       f"{s}'s {label} is counted at {fmt(Decimal(0))} from “{quote[:160]}”, which contains "
                                       f"“{_NEG.search(plain).group(0)}”. A person must confirm it.", s, [lid], "independent re-reading"))
                if comp.kind == "confirmed" and not quantified and _HEDGE.search(without_minimum_period(plain)):
                    out.append(Finding("qualified_figure_counted", "critical", "A counted price may be qualified",
                                       f"{s}'s {label} is counted from “{quote[:160]}”, which contains "
                                       f"“{_HEDGE.search(without_minimum_period(plain)).group(0)}”. A person must confirm it is a firm price for the whole term.",
                                       s, [lid], "independent re-reading"))
        # Figures in the supplier's documents that the comparison does not account for, or cannot read.
        own = [l for l in lines if l.supplier == s]
        read = []  # (document, version, sentence, the costs it is about)
        for doc, text, *rest in passages.get(s, []):
            version = rest[0] if rest else 1
            previous: list[str] = []
            for sentence in segments(text):
                named = categories_in(sentence) or (previous if _PRONOUN.match(sentence) else [])
                previous = categories_in(sentence) or previous
                read.append((doc, version, sentence, named))
        newest = {}
        for doc, version, _, _ in read:
            newest[doc] = max(version, newest.get(doc, 0))
        # A document replaced by a later one of the same name no longer speaks for the supplier.
        read = [r for r in read if r[1] == newest[r[0]]]
        seen: dict[tuple, int] = {}
        for _, _, sentence, named in read:
            for m in find_money(sentence):
                for cat in named:
                    seen[cat, abs(m.amount)] = seen.get((cat, abs(m.amount)), 0) + 1

        for doc, version, sentence, named in read:
            why = reservation_in(sentence, priced=bool(named or find_money(sentence)))
            if why and not _settled(named, version, sc, own):
                out.append(Finding("reservation", "critical", "The supplier's wording qualifies its offer",
                                   f"{s}, {doc}: “{sentence[:160]}” suggests that {why}.", s, [], "independent re-reading"))
            if unreadable_amounts(sentence):
                out.append(Finding("unreadable_amount", "critical", "An amount cannot be read reliably",
                                   f"{s}, {doc}: “{sentence[:160]}”. Confirm the figure in plain form, for example 30,000.",
                                   s, [], "independent re-reading"))
                continue
            bare = _BARE_FIGURE.search(sentence) if _MONEY_WORD.search(sentence) and not find_money(sentence) else None
            if bare:
                out.append(Finding("unused_figure", "critical", "A price in the documents is not used",
                                   f"{s}, {doc}: “{sentence[:160]}” states {bare.group(0)} without a currency.",
                                   s, [], "independent re-reading"))
            # A conditional discount is reported and deliberately not applied.
            if (_NOT_A_PRICE.search(sentence) or named == ["discount"]) and not _CHARGE.search(sentence):
                continue
            totals = {abs(comp.term_amount) for cat, comp in sc.components.items()
                      if cat in named and comp.term_amount is not None}  # a cost restated over the whole term
            for m in find_money(sentence):
                # "An additional hosting charge" that matches a counted figure is a second charge, not a repeat.
                extra = _EXTRA.search(sentence) and any(seen[cat, abs(m.amount)] > 1 for cat in named)
                if m.amount == 0 or not extra and (abs(m.amount) in totals | {sc.known_total}
                                                   or _accounted(m.amount, named, sentence, own)):
                    continue
                out.append(Finding("unused_figure", "critical", "A price in the documents is not used",
                                   f"{s}, {doc}: “{sentence[:160]}” states {m.raw.strip()}, which is not part of the "
                                   "counted total. Check it is not a competing or additional price.",
                                   s, [], "independent re-reading"))
                break
    return out


BLOCKING = {"uncited_figure", "unknown_as_zero", "recalc_mismatch", "criteria_changed",
            "inclusion_challenged", "qualified_figure_counted"}
