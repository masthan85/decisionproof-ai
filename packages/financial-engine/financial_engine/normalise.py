"""Commercial normalisation in exact decimal arithmetic. Unknown costs are never zero."""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from financial_engine.money import DEMO_RATES_VERSION, convert, fmt, q
from evidence_engine.types import CATEGORY_LABEL, CostLine

DEFAULT_REQUIRED = ["licence", "implementation", "support", "migration", "hosting"]


@dataclass
class Component:
    category: str
    kind: str                     # confirmed | included | estimated | unknown | optional | excluded | contradictory
    status: str                   # evidence status vocabulary
    term_amount: Decimal | None   # in base currency over the evaluation term
    explanation: str
    line_ids: list[int] = field(default_factory=list)
    stated: str = ""

    def to_dict(self):
        return {"category": self.category, "label": CATEGORY_LABEL.get(self.category, self.category), "kind": self.kind,
                "status": self.status, "term_amount": None if self.term_amount is None else str(q(self.term_amount)),
                "display": fmt(self.term_amount) if self.kind != "included" else "Included",
                "explanation": self.explanation, "line_ids": self.line_ids, "stated": self.stated}


@dataclass
class SupplierCost:
    supplier: str
    components: dict[str, Component]
    known_total: Decimal
    unknowns: list[str]
    assumptions: list[str]
    headline: Decimal | None
    optional_total: Decimal
    notes: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return not self.unknowns


def term_amount(line: CostLine, term_months: int, base: str) -> tuple[Decimal | None, str]:
    """Return the line's cost over the evaluation term in the base currency, and how it was worked out."""
    if line.basis == "included":
        return Decimal("0"), "Included, so nothing is added."
    if line.amount is None or line.basis in ("unknown", "excluded"):
        return None, "No figure given, so it stays unknown."
    a = line.amount
    parts = []
    if line.pricing and line.pricing.basis == "unit":
        terms = line.pricing
        if terms.unresolved or not terms.quantity or not terms.quantity_source:
            return None, "Rate without supported quantity"
        parts.append(f"{fmt(a, line.currency)} per {terms.unit} × {terms.quantity}")
        a *= terms.quantity
    # A price says nothing about a contract length it was not quoted for, so it is never pro-rated or stretched.
    quoted = line.term_months
    if quoted and (quoted != term_months if line.basis == "per_term" else quoted < term_months):
        return None, f"{fmt(a, line.currency)} is quoted for {quoted} months, so the {term_months}-month cost is unknown."
    if line.basis in ("per_month", "per_year") and line.min_months and line.min_months > term_months:
        return None, (f"{fmt(a, line.currency)} carries a minimum of {line.min_months} months, longer than the "
                      f"{term_months}-month comparison, so the cost is unknown.")
    if line.basis == "per_month":
        total = a * term_months
        parts.append(f"{fmt(a, line.currency)} × {term_months} months")
    elif line.basis == "per_year":
        years_full, rem = divmod(term_months, 12)
        if line.escalation_pct:
            g = Decimal(1) + line.escalation_pct / Decimal(100)
            total = sum((a * (g ** y) for y in range(years_full)), Decimal(0))
            if rem:
                total += a * (g ** years_full) * Decimal(rem) / Decimal(12)
            parts.append(f"{fmt(a, line.currency)} a year rising {line.escalation_pct}% a year over {term_months} months")
        else:
            total = a * Decimal(term_months) / Decimal(12)
            parts.append(f"{fmt(a, line.currency)} × {Decimal(term_months) / 12:g} years")
    elif line.basis == "per_term":
        total = a
        parts.append(f"{fmt(a, line.currency)} for the whole term")
    else:
        total = a
        parts.append(f"{fmt(a, line.currency)} one-off")
    if line.currency != base:
        conv = convert(total, line.currency, base)
        parts.append(f"converted to {base} at {DEMO_RATES_VERSION} rates = {fmt(conv, base)}")
        total = conv
    return total, "; ".join(parts) + "."


def normalise(lines: list[CostLine], suppliers: list[str], term_months: int = 36, base: str = "GBP",
              required: list[str] | None = None) -> dict[str, SupplierCost]:
    required = required or DEFAULT_REQUIRED
    out: dict[str, SupplierCost] = {}
    for s in suppliers:
        own = [l for l in lines if l.supplier == s]
        comps: dict[str, Component] = {}
        notes: list[str] = []
        assumptions: list[str] = []
        optional_total = Decimal(0)
        discount_total = Decimal(0)
        by_cat: dict[str, list[CostLine]] = {}
        for l in own:
            by_cat.setdefault(l.category, []).append(l)
        for cat, group in by_cat.items():
            # Only a document that says it is a revision (or answers a question) supersedes earlier figures.
            # A later document that does not say so is compared, so a disagreement shows as a contradiction.
            rev_versions = [l.evidence.document_version for l in group if l.evidence and "revision" in l.qualifiers]
            if rev_versions:
                latest_v = max(rev_versions)
                superseded = [l for l in group if l.evidence and l.evidence.document_version < latest_v]
                if superseded:
                    notes.append(f"{CATEGORY_LABEL.get(cat, cat)}: revised quotation (version {latest_v}) supersedes earlier figures.")
                group = [l for l in group if not l.evidence or l.evidence.document_version >= latest_v]
            failed = [l for l in group if l.evidence and l.evidence.gate == "failed"]
            group = [l for l in group if not (l.evidence and l.evidence.gate == "failed")]
            if failed and not group:
                comps[cat] = Component(cat, "unknown", "unreadable", None, "The only extracted figure failed the provenance check.",
                                       [l.id for l in failed])
                continue
            if cat == "discount":
                for l in group:
                    amt, how = term_amount(l, term_months, base)
                    if amt is not None:
                        discount_total += amt
                        notes.append(f"Discount applied: {how}")
                continue
            optional = [l for l in group if "optional" in l.qualifiers]
            for l in optional:
                amt, _ = term_amount(l, term_months, base)
                if amt:
                    optional_total += amt
            group = [l for l in group if "optional" not in l.qualifiers]
            if not group:
                continue
            # Duplicates: identical figure cited more than once counts once.
            distinct: dict[tuple, CostLine] = {}
            for l in group:
                k = (l.basis, l.amount, l.currency, l.pricing.quantity if l.pricing else None)
                if k in distinct:
                    l.duplicate_of = distinct[k].id
                    notes.append(f"{CATEGORY_LABEL.get(cat, cat)}: the same figure appears more than once and is counted once.")
                else:
                    distinct[k] = l
            uniq = list(distinct.values())
            priced = [l for l in uniq if l.basis not in ("included", "unknown", "excluded")]
            included = [l for l in uniq if l.basis == "included"]
            if len(priced) > 1:
                vals = [term_amount(l, term_months, base)[0] for l in priced]
                if len(set(q(v) for v in vals if v is not None)) > 1:
                    comps[cat] = Component(cat, "contradictory", "contradictory", None,
                                           "The supplier states different figures: " + ", ".join(fmt(v) for v in vals if v is not None) + ".",
                                           [l.id for l in priced])
                    for l in priced:
                        l.status = "contradictory"
                    continue
            if priced and included:
                comps[cat] = Component(cat, "contradictory", "contradictory", None,
                                       "The supplier says this is included and also gives a price.",
                                       [l.id for l in priced + included])
                continue
            line = priced[0] if priced else uniq[0]
            amt, how = term_amount(line, term_months, base)
            stated = line.evidence.quote if line.evidence else ""
            if line.basis == "included":
                comps[cat] = Component(cat, "included", "verified", Decimal(0), how, [line.id], stated)
            elif amt is None:
                comps[cat] = Component(cat, "unknown", line.status if line.status != "verified" else "requires_clarification",
                                       None, line.note or how, [line.id], stated)
            else:
                assumed = any(x in line.qualifiers for x in ("estimated", "from", "conditional"))
                calc = line.basis in ("per_month", "per_year") or line.currency != base or (line.term_months and line.term_months != term_months)
                kind = "estimated" if assumed else "confirmed"
                status = "assumed" if assumed else ("calculated" if calc else "verified")
                if assumed:
                    assumptions.append(f"{CATEGORY_LABEL.get(cat, cat)} is described as {', '.join(x for x in line.qualifiers if x in ('estimated','from','conditional'))}.")
                if line.currency != base:
                    assumptions.append(f"{CATEGORY_LABEL.get(cat, cat)} converted from {line.currency} at {DEMO_RATES_VERSION} demonstration rates.")
                comps[cat] = Component(cat, kind, status, amt, how, [line.id], stated)
        for cat in required:
            if cat not in comps:
                comps[cat] = Component(cat, "unknown", "missing", None,
                                       "No figure or inclusion statement found in any document from this supplier.", [])
        known = sum((c.term_amount for c in comps.values() if c.term_amount is not None), Decimal(0)) + discount_total
        unknowns = [c for c, comp in comps.items() if comp.term_amount is None]
        lic = comps.get("licence")
        out[s] = SupplierCost(s, comps, known, unknowns, assumptions,
                              lic.term_amount if lic and lic.term_amount is not None else None, optional_total, notes)
    return out
