"""Does every sentence of an explanation follow from the figures stored with it?

Works on a decision snapshot. Each sentence must be one the data supports: a threshold, a stated assumption,
the comparison rebuilt from the totals, or a fixed sentence. It checks consistency with the engine's own
figures, so it cannot tell whether those figures were read correctly from the documents.
"""
from __future__ import annotations

import re
from decimal import Decimal

from evidence_engine.types import CATEGORY_LABEL
from financial_engine.money import display_currency, fmt

def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z“\"])", text or "") if s.strip()]


def _comparisons(snapshot: dict) -> set[str]:
    """The sentence a recommendation has to carry, rebuilt from the stored totals."""
    d, suppliers = snapshot["decision"], snapshot["suppliers"]
    totals = {s: Decimal(x["known_total"]) for s, x in suppliers.items()}
    eligible = d.get("eligible") or list(totals)
    complete = {s: totals[s] for s in eligible if suppliers[s]["complete"]}
    winner = d.get("recommended")
    if winner not in complete or complete[winner] != min(complete.values()):
        return set()
    with display_currency(snapshot.get("base_currency", "GBP")):
        lead = f"{winner} has the lowest complete, cited total at {fmt(complete[winner])}"
        rivals = sorted((s for s in eligible if s != winner), key=totals.get)
        if not rivals:
            return {f"{lead}."}
        gap = totals[rivals[0]] - totals[winner]  # the engine subtracts before rounding, so allow a penny
        return {f"{lead}, {fmt(gap + p)} below {rivals[0]}." for p in (Decimal(0), Decimal("0.01"), Decimal("-0.01"))}


def _supported(snapshot: dict) -> set[str]:
    """Every sentence this decision, in this state, is entitled to say."""
    d, suppliers = snapshot["decision"], snapshot["suppliers"]
    winner, state = d.get("recommended"), d.get("state")
    totals = {s: Decimal(x["known_total"]) for s, x in suppliers.items()}
    complete = {s: v for s, v in totals.items() if suppliers[s]["complete"] and s in (d.get("eligible") or totals)}
    # The engine adds this only when it downgrades a result because nobody has approved the criteria.
    unapproved = state == "conditional_recommendation" and snapshot.get("criteria_approved") is not True
    out = {"The evaluation criteria have not been approved yet."} if unapproved else set()
    for t in d.get("thresholds", []):
        out.update(_sentences(t.get("explanation", "")))
    for s in suppliers.values():
        for note in s.get("assumptions", []):
            out.update(_sentences(note))
            out.update(_sentences("It rests on: " + note))
    if winner:
        if state == "verified_recommendation" or unapproved:
            out.add("Every figure in its total is cited and no open gap can change the result.")
        return out | _comparisons(snapshot)

    # No recommendation: only the reasons that are actually true of this decision.
    with display_currency(snapshot.get("base_currency", "GBP")):
        if state == "insufficient_evidence":
            out.add("No winner can be justified yet.")
            if not complete:
                out.add("No supplier has a complete, cited total.")
        if complete:
            low = min(complete.values())
            cheapest = [s for s, v in complete.items() if v == low]
            out.add(f"{cheapest[0]} ranks first, but whether it meets the mandatory requirements is unclear.")
            if len(cheapest) > 1:
                out.update({f"{' and '.join(cheapest)} tie at {fmt(low)}.", "Cost cannot separate them."})
    for s, x in suppliers.items():
        clashing = [CATEGORY_LABEL[c].lower() for c, comp in x["components"].items() if comp["kind"] == "contradictory"]
        if clashing and state == "conflicting_evidence":
            out.update({f"{s} gives conflicting figures for {', '.join(clashing)}.",
                        "No recommendation until the conflict is resolved."})
    if state == "no_eligible_supplier":
        out.add("No supplier meets every mandatory requirement.")
    findings = snapshot.get("findings", [])
    for f in findings:  # a hold quotes the finding that caused it
        out.update(_sentences(f.get("detail", "")))
        for n in range(1, len(findings) + 1):
            out.update(_sentences(f"The independent challenge could not confirm the result: {f.get('detail', '')} "
                                  f"({n} blocking finding{'s' if n > 1 else ''}.)"))
    return out


def applies(snapshot: dict) -> bool:
    """Only cost comparisons can be checked: a weighted score rests on people's judgements."""
    return not any("score" in row for row in snapshot["decision"].get("ranking", []))


def problems(snapshot: dict) -> list[str]:
    d = snapshot["decision"]
    if not applies(snapshot):
        return []
    supported, said = _supported(snapshot), _sentences(d.get("explanation", ""))
    if not said:
        return ["There is no explanation."]
    out = [s for s in said if s not in supported]
    if d.get("recommended") and not _comparisons(snapshot).intersection(said):
        out.append("The comparison of totals is missing.")
    return out
