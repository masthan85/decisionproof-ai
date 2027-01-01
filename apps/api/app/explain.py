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

FIXED = {"No winner can be justified yet.", "No supplier has a complete, cited total.",
         "Cost cannot separate them.", "No recommendation until the conflict is resolved.",
         "The evaluation criteria have not been approved yet.",
         "Every figure in its total is cited and no open gap can change the result."}


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=\.)\s+(?=[A-Z“\"])", text or "") if s.strip()]


def _supported(snapshot: dict) -> set[str]:
    d, suppliers = snapshot["decision"], snapshot["suppliers"]
    out = set(FIXED)
    for t in d.get("thresholds", []):
        out.update(_sentences(t.get("explanation", "")))
    for s in suppliers.values():
        for note in s.get("assumptions", []):
            out.update(_sentences(note))
            out.update(_sentences("It rests on: " + note))
    totals = {s: Decimal(x["known_total"]) for s, x in suppliers.items()}
    complete = {s: v for s, v in totals.items() if suppliers[s]["complete"] and s in (d.get("eligible") or totals)}
    winner = d.get("recommended")
    with display_currency(snapshot.get("base_currency", "GBP")):
        if winner in complete and complete[winner] == min(complete.values()):
            lead = f"{winner} has the lowest complete, cited total at {fmt(complete[winner])}"
            rivals = sorted((s for s in (d.get("eligible") or totals) if s != winner), key=totals.get)
            out.add(f"{lead}, {fmt(totals[rivals[0]] - totals[winner])} below {rivals[0]}." if rivals else f"{lead}.")
        if complete:
            low = min(complete.values())
            tied = [s for s, v in complete.items() if v == low]
            if len(tied) > 1:
                out.add(f"{' and '.join(tied)} tie at {fmt(low)}.")
    for s, x in suppliers.items():
        clashing = [CATEGORY_LABEL[c].lower() for c, comp in x["components"].items() if comp["kind"] == "contradictory"]
        if clashing:
            out.add(f"{s} gives conflicting figures for {', '.join(clashing)}.")
    for f in snapshot.get("findings", []):  # a hold quotes the finding that caused it
        out.update(_sentences(f.get("detail", "")))
    return out


def problems(snapshot: dict) -> list[str]:
    d = snapshot["decision"]
    if d.get("mode") == "weighted":
        return []
    supported = _supported(snapshot)
    return [s for s in _sentences(d.get("explanation", "")) if s not in supported]
