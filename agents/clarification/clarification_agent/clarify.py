"""Choose the smallest set of questions that can resolve decision-critical uncertainty."""
from __future__ import annotations

from decision_engine.decision import Decision
from financial_engine.normalise import SupplierCost
from evidence_engine.types import CATEGORY_LABEL

TEMPLATES = {
    "migration": "Please confirm the total fixed cost of data migration for this project, including extraction, transformation, reconciliation and cut-over support.",
    "implementation": "Please confirm the total fixed cost of implementation, including configuration, testing and go-live support.",
    "support": "Please confirm the cost of support over the full contract term, including the service hours and response times it covers.",
    "hosting": "Please confirm the hosting and infrastructure cost over the full contract term, and whether it is fixed or usage-based.",
    "licence": "Please confirm the total licence or subscription cost over the full contract term.",
    "training": "Please confirm the cost of training, or confirm that it is included.",
    "exit": "Please confirm any exit or termination charges.",
}


def plan(costs: dict[str, SupplierCost], decision: Decision, eligibility_unclear: list[str] | None = None) -> list[dict]:
    qs: list[dict] = []
    for t in decision.thresholds:
        cats = t.categories
        label = " and ".join(CATEGORY_LABEL.get(c, c).lower() for c in cats)
        if t.kind == "unknown":
            if t.can_change_winner:
                qs.append({
                    "supplier": t.supplier, "categories": cats, "priority": 1, "impact": "can_change_winner",
                    "missing": f"{t.supplier}'s {label} cost",
                    "why": t.explanation,
                    "decision_at_stake": f"Whether {t.supplier} or {t.rival} is recommended." if t.rival else "Which supplier is recommended.",
                    "threshold": None if t.value is None else str(t.value), "threshold_display": t.to_dict()["display"],
                    "question": " ".join(TEMPLATES.get(c, f"Please confirm the {CATEGORY_LABEL.get(c, c).lower()} cost.") for c in cats),
                    "ask": True,
                })
            else:
                qs.append({
                    "supplier": t.supplier, "categories": cats, "priority": 3, "impact": "cannot_change_winner",
                    "missing": f"{t.supplier}'s {label} cost", "why": t.explanation,
                    "decision_at_stake": "None: the outcome is the same whatever the answer.",
                    "threshold": None, "threshold_display": None,
                    "question": " ".join(TEMPLATES.get(c, "") for c in cats), "ask": False,
                })
        elif t.kind == "estimate" and t.can_change_winner:
            qs.append({
                "supplier": t.supplier, "categories": cats, "priority": 2, "impact": "can_change_winner",
                "missing": f"A firm figure for {t.supplier}'s estimated {label}", "why": t.explanation,
                "decision_at_stake": f"Whether {t.supplier} or {t.rival} is recommended.",
                "threshold": None if t.value is None else str(t.value), "threshold_display": t.to_dict()["display"],
                "question": f"Your {label} is stated as an estimate. Please confirm a fixed figure for the full term, or a maximum.",
                "ask": True,
            })
    for s in eligibility_unclear or []:
        qs.append({"supplier": s, "categories": [], "priority": 1, "impact": "eligibility",
                   "missing": f"Evidence that {s} meets every mandatory requirement",
                   "why": "An unclear mandatory requirement could make this supplier ineligible.",
                   "decision_at_stake": f"Whether {s} can be considered at all.", "threshold": None, "threshold_display": None,
                   "question": "Please provide evidence for each mandatory requirement listed in the request.", "ask": True})
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            if comp.kind == "contradictory":
                qs.append({"supplier": s, "categories": [cat], "priority": 1, "impact": "conflict",
                           "missing": f"Which {CATEGORY_LABEL[cat].lower()} figure {s} intends",
                           "why": comp.explanation, "decision_at_stake": "The supplier's total cannot be calculated until this is resolved.",
                           "threshold": None, "threshold_display": None,
                           "question": f"Your documents give different {CATEGORY_LABEL[cat].lower()} figures. Please confirm the correct one.",
                           "ask": True})
    qs.sort(key=lambda x: (x["priority"], x["supplier"]))
    return qs
