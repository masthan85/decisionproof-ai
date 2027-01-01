"""Deterministic, rule-based extraction of commercial cost lines from document spans.

This works offline and is the default. An optional language-model extractor can propose
additional lines, but every proposed line must pass the same provenance gate before use.
"""
from __future__ import annotations

import re
from decimal import Decimal

from evidence_engine.language import (EXCLUSION_WORD, INCLUDED, NOT_INCLUDED, VAT_EXCLUSIVE, minimum_months, qualifiers_in,
                                      states_included, without_minimum_period)
from evidence_engine.pricing import interpret
from evidence_engine.types import CostLine, Evidence
from financial_engine.money import find_money, unreadable_amounts
from evidence_engine.readers import Span

CATEGORY_TERMS = [
    ("migration", r"\b(data\s+)?migrat\w*"),
    ("implementation", r"\bimplementation\b|\bset[- ]?up\b|\bonboarding\b|\bconfiguration\b|\bdeployment\b"),
    ("support", r"\bsupport\b|\bmaintenance\b"),
    ("hosting", r"\bhosting\b|\binfrastructure\b|\bcloud\s+(?:costs?|fees?|charges?)\b"),
    ("training", r"\btraining\b"),
    ("exit", r"\bexit\b|\btermination\b|\boffboarding\b"),
    ("discount", r"\bdiscount\b"),
    ("licence", r"\blicen[cs](?:e|ing)\b|\bsubscription\b|\bplatform fee\b|\bcontract value\b|\bfixed price\b"),
]
# phrases
UNKNOWN = re.compile(r"\bto be confirmed\b|\bTBC\b|\bTBD\b|\bto be agreed\b|\bafter discovery\b|\bon request\b|\bpending\b|\bPOA\b", re.I)
PER_YEAR = re.compile(r"per\s+(year|annum)|\bannual(ly)?\b|\bp\.?a\.?\b|/\s?(yr|year)|\ba year\b|\byearly\b", re.I)
PER_MONTH = re.compile(r"per\s+month|\bmonthly\b|/\s?(mo|month)\b|\bpcm\b|\ba month\b", re.I)
ONE_TIME = re.compile(r"one[- ]?off|one[- ]?time|\bfixed\b|\bonce\b|\bsingle payment\b", re.I)
# The length a price was quoted for. Other periods in the same sentence (a minimum or rolling contract, a
# warranty, quote validity, payment days) say nothing about what the figure covers, so they are not matched.
_COUNT = r"(?:one|two|three|four|five|\d{1,3})"
_PRICED = r"(?:term\b|licen[cs]e|subscription|agreement|contract|total|price|period)"
TERM = re.compile(
    rf"(?<!minimum )(?<!min )\b(?P<span>{_COUNT})[- ](?P<span_unit>month|year) (?={_PRICED})|"
    rf"(?<!valid )(?<!warranty )(?<!warranted )(?<!guaranteed )(?<!supported )"
    rf"\b(?:over|for) (?:a |the )?(?:initial )?(?P<n>{_COUNT})[- ](?P<unit>month|year)s?\b|"
    r"\btotal contract value\b|\bfor the term\b", re.I)
ESTIMATE = re.compile(r"\bestimat\w*|\bapprox\w*|\bindicative\b|\baround\b|\bc\.\s?\d", re.I)
OPTIONAL = re.compile(r"\boptional\b|\bif required\b|\badd-on\b", re.I)
ESCALATION = re.compile(r"(?:increase|rise|uplift|escalat\w*)[^%]{0,30}?(\d{1,2}(?:\.\d+)?)\s?%", re.I)
# The figure must be the discount itself: "a fee of £60,000 applies after any discount" is a charge.
DISCOUNT_FIGURE = re.compile(
    r"\bdiscounts?(?:\s+(?:of|is|worth|applied|amounting to))?[\s:|(\-–−]*(?:\d+(?:\.\d+)?\s?%[\s:(=]*)?"
    r"(?=[£$€₹\d]|GBP|USD|EUR|INR)|"
    r"(?:[£$€₹]|\b(?:GBP|USD|EUR|INR))\s?\d[\d,]*(?:\.\d+)?\s?(?:[kKmM]\b)?\s+(?:\w+\s+)?discount", re.I)
# A liability cap or turnover figure describes the supplier. It is a price only if the sentence says so.
ABOUT_THE_SUPPLIER = re.compile(r"\b(?:liability|indemnity|turnover|revenue)\b", re.I)
CHARGING = re.compile(r"\b(?:price[ds]?|fees?|costs?|charge[sd]?|pay\w*|invoice[sd]?|premium)\b", re.I)
WORDS_YEARS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def categories_in(text: str) -> list[str]:
    found = []
    for cat, pat in CATEGORY_TERMS:
        if re.search(pat, text, re.I):
            found.append(cat)
    # "fixed price" or "contract value" names the licence only when no specific service is named:
    # "fixed price for data migration is £7,500" is a migration cost, not a licence.
    if "licence" in found and len(found) > 1 and not re.search(r"\blicen[cs](?:e|ing)\b|\bsubscription\b|\bplatform fee\b", text, re.I):
        found.remove("licence")
    # keep order of appearance
    found.sort(key=lambda c: re.search(dict(CATEGORY_TERMS)[c], text, re.I).start())
    return found


def basis_of(text: str) -> str:
    if PER_MONTH.search(text):
        return "per_month"
    if PER_YEAR.search(text):
        return "per_year"
    if TERM.search(text):
        return "per_term"
    if ONE_TIME.search(text):
        return "one_time"
    return "one_time"


def stated_term_months(text: str) -> int | None:
    # "Total contract value £145,000 over three years": the length may follow another term phrase.
    m = next((x for x in TERM.finditer(text) if any(x.groups())), None)
    if not m:
        return None
    count = (m["n"] or m["span"]).lower()
    years = (m["unit"] or m["span_unit"]).lower() == "year"
    return (WORDS_YEARS.get(count) or int(count)) * (12 if years else 1)


PRONOUN = re.compile(r"^(?:it|this|these|they|that)\b", re.I)
SEGMENT = re.compile(r"(?<=[;.!?])\s+(?=[A-Z£$€₹])|;\s*")


def segments(text: str) -> list[str]:
    """Split a passage into clauses so that each figure is read with its own words (basis, qualifiers, category)."""
    parts = [p.strip(" .;") for p in SEGMENT.split(text) if p and p.strip(" .;")]
    return parts or [text]


def extract_lines(supplier: str, doc_id: str, doc_name: str, version: int, spans: list[Span],
                  context_categories: list[str] | None = None) -> tuple[list[CostLine], list[dict]]:
    """Return cost lines and notes (ambiguities, qualified figures, hidden text skipped).

    Fail-safe rule: a figure is counted only when its clause states one firm price for one named cost. Negations,
    ranges, unit rates, conditions, minimums, partial terms and clauses with several prices become questions.

    context_categories: for a reply to a clarification, the costs that were asked about. A reply clause
    with a figure but no cost name is read as answering that question, and is labelled so.
    """
    lines: list[CostLine] = []
    notes: list[dict] = []
    for sp in spans:
        if sp.hidden:
            notes.append({"kind": "hidden_text", "locator": sp.locator, "text": sp.text})
            continue
        ev = Evidence(document_id=doc_id, document_name=doc_name, document_version=version,
                      locator=sp.locator, quote=sp.text, method=sp.method)
        previous: list[str] = []
        for text in segments(sp.text):
            # "There is no separate charge for hosting; it is included": a pronoun refers to the previous clause's cost.
            carry = previous if (not categories_in(text) and PRONOUN.match(text)) else None
            if ABOUT_THE_SUPPLIER.search(text) and not CHARGING.search(text) and not categories_in(text):
                continue
            # "The minimum term is 36 months", said on its own, belongs to the charge just read.
            if lines and not categories_in(text) and minimum_months(text):
                lines[-1].min_months = minimum_months(text)
            # A continuation may restrict the preceding charge, including across PDF spans.
            if (lines and not categories_in(text) and re.search(
                    r"\b(?:per|each(?! month)|every|extra[s]?|separately|only|subject to|unless|limited|minimum|maximum|if|excluding)\b",
                    without_minimum_period(text), re.I)):
                prior = lines[-1]
                if prior.amount is not None:
                    prior.amount, prior.basis, prior.status = None, "unknown", "requires_clarification"
                    prior.note = "Confirm linked qualification: " + text[:180]
                    if prior.pricing:
                        from dataclasses import replace
                        prior.pricing = replace(prior.pricing, scope_limitations=text, unresolved=prior.note)
                    notes.append(dict(kind="continuation", locator=sp.locator, detail=prior.note))
            start = len(lines)
            _read_clause(text, supplier, ev, context_categories, lines, notes, sp, carry)
            prices = find_money(text)
            for line in lines[start:]:
                terms = interpret(text, prices[0].raw if prices else None, line.basis,
                                  line.term_months, [line.category],
                                  str(prices[0].amount) if prices else None, prices[0].currency if prices else None)
                line.pricing = terms
                if terms.unresolved and line.amount is not None:
                    line.status, line.basis, line.amount = "requires_clarification", "unknown", None
                    line.note = terms.unresolved
                    line.qualifiers.append(terms.unresolved)
            previous = categories_in(text) or previous
    return lines, notes


def _qualified(supplier, cats, ev, why: list[str], figure: str, lines, notes, sp, contextual=False):
    if cats == ["discount"]:
        # A conditional discount is reported, never applied: applying it would lower a total on a promise.
        notes.append({"kind": "qualified_figure", "locator": sp.locator, "text": ev.quote,
                      "detail": f"Discount {figure} not applied: {', '.join(why)}."})
        return
    for c in cats:
        line = CostLine(supplier, c, "unknown", None, "GBP", [w for w in why], _copy(ev), status="requires_clarification",
                        note=f"The document gives {figure} but as {', and '.join(why)}. It is not counted until clarified.")
        if contextual:
            line.note = "Read as the answer to the clarification, but " + line.note[0].lower() + line.note[1:]
        lines.append(line)
    notes.append({"kind": "qualified_figure", "locator": sp.locator, "text": ev.quote,
                  "detail": f"{figure}: {', '.join(why)}. Counted as unknown."})


def _read_clause(text, supplier, ev, context_categories, lines, notes, sp, carry=None):
    # A prerequisite named after a conditional price is not a separate offer.
    # Retain the complete clause for the qualification check and evidence.
    parts = re.split(r"\b(?:if|provided that) (?:purchased|bought|ordered|bundled) with\b",
                     text, maxsplit=1, flags=re.I)
    subject = parts[0] if len(parts) == 2 and find_money(parts[0]) and not find_money(parts[1]) else text
    cats = categories_in(subject) or list(carry or [])
    contextual = False
    monies = find_money(text)
    if cats and context_categories and set(cats) & set(context_categories):
        others = [c for c in cats if c not in context_categories]
        cats = [c for c in cats if c in context_categories]
        if others and monies:
            # "Migration: no charge, but implementation rises to £40,000": the figure may belong to another cost.
            _qualified(supplier, cats, ev, [f"a reply that also changes {', '.join(others)}"],
                       ", ".join(mm.raw.strip() for mm in monies), lines, notes, sp)
            notes.append({"kind": "reply_out_of_scope", "detail": f"The reply also mentions {', '.join(others)} "
                          f"({text!r}). It was not used: changes beyond the question need a revised quote."})
            return
    if not cats and context_categories and len(context_categories) == 1 and (monies or INCLUDED.search(text) or UNKNOWN.search(text)):
        cats, contextual = list(context_categories), True
    if not cats:
        return
    quals = []
    if ESTIMATE.search(text):
        quals.append("estimated")
    if OPTIONAL.search(text):
        quals.append("optional")
    esc = ESCALATION.search(text)

    # Costs named after an exclusion word ("£140,000 excluding hosting") are excluded, not priced.
    excluded = []
    m = EXCLUSION_WORD.search(text)
    if m and any(v.start() <= m.end() + 12 and m.start() < v.end() for v in VAT_EXCLUSIVE.finditer(text)):
        m = None  # "excluding VAT" is a tax statement, recorded at document level
    unpriced_exclusion = False
    if m:
        excluded = [c for c in categories_in(text[m.end():])]
        priced_cats = [c for c in categories_in(text[:m.start()])] or [c for c in cats if c not in excluded]
        for c in excluded:
            lines.append(CostLine(supplier, c, "excluded", None, "GBP", quals, _copy(ev), status="missing",
                                  note="Stated as excluded from the quoted price."))
        cats = [c for c in priced_cats if c not in excluded]
        unpriced_exclusion = not excluded
        if not cats:
            return
    if unreadable_amounts(text):
        for c in cats:
            lines.append(CostLine(supplier, c, "unknown", None, "GBP", quals, _copy(ev), status="requires_clarification",
                                  note="The amount is written in a way that cannot be read reliably. Confirm it."))
        return
    if UNKNOWN.search(text) and not monies:
        for c in cats:
            lines.append(CostLine(supplier, c, "unknown", None, "GBP", quals, _copy(ev), status="requires_clarification",
                                  note="The supplier names this cost but gives no figure."))
        return
    if NOT_INCLUDED.search(text) and not monies:
        for c in cats:
            lines.append(CostLine(supplier, c, "excluded", None, "GBP", quals, _copy(ev), status="missing",
                                  note="Stated as not included, and no price is given."))
        return
    if not monies:
        if states_included(text):
            for c in cats:
                if c == "licence" and len(cats) > 1:
                    continue  # "fixed price ... includes X" names the licence, it does not include it
                lines.append(CostLine(supplier, c, "included", Decimal("0"), "GBP", quals, _copy(ev), status="verified",
                                      note="Stated as included."))
        elif INCLUDED.search(text):
            _qualified(supplier, cats, ev, ["an inclusion limited to part of the term"], "an inclusion", lines, notes, sp, contextual)
        return
    distinct = {(mm.amount, mm.currency) for mm in monies}
    figure = ", ".join(mm.raw.strip() for mm in monies)
    parsed = interpret(text, monies[0].raw, basis_of(text), None, cats)
    why = [w for kind, w in qualifiers_in(text) if kind != "unit_rate" or parsed.quantity is None]
    if unpriced_exclusion:
        why.append("an exclusion of work that is not priced")
    if len(distinct) > 1:
        why.append("several prices in one clause")
    if "optional" in quals and not why:
        pass
    elif why:
        _qualified(supplier, cats, ev, why, figure, lines, notes, sp, contextual)
        return
    money = monies[0]
    if len(cats) > 1 and not INCLUDED.search(text):
        notes.append({"kind": "ambiguous", "locator": sp.locator, "text": ev.quote,
                      "detail": f"One price covers {', '.join(cats)}. Not counted until the supplier splits it."})
        _qualified(supplier, cats, ev, ["one price for several costs"], figure, lines, notes, sp, contextual)
        return
    cat = cats[0]
    if cat == "licence" and states_included(text):
        # e.g. "Fixed price of £150,000 for 36 months, all services included"
        for c in ("implementation", "support", "migration", "hosting"):
            if re.search(dict(CATEGORY_TERMS)[c], text, re.I) or re.search(r"\ball services\b", text, re.I):
                lines.append(CostLine(supplier, c, "included", Decimal("0"), "GBP", quals, _copy(ev), status="verified",
                                      note="Stated as included in the fixed price."))
    b = basis_of(text)
    amount = money.amount
    if cat == "discount" or re.search(r"\bdiscount\b", text, re.I):
        if not DISCOUNT_FIGURE.search(text):
            notes.append({"kind": "qualified_figure", "locator": sp.locator, "text": ev.quote,
                          "detail": f"{figure} is not clearly the discount. It is neither added nor subtracted."})
            return
        amount = -abs(amount)
        cat = "discount"
    status = "assumed" if "estimated" in quals else "verified"
    line = CostLine(supplier, cat, b, amount, money.currency, quals, _copy(ev),
                    term_months=stated_term_months(text) if b != "one_time" else None,
                    escalation_pct=Decimal(esc.group(1)) if esc else None, status=status, min_months=minimum_months(text))
    if contextual:
        line.note = "Read as the answer to the clarification about this cost."
    lines.append(line)


def _copy(ev: Evidence) -> Evidence:
    return Evidence(**ev.to_dict())
