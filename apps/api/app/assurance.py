"""Assurance supervisor, stress test and negotiation points. Code only: no model, and nothing is written.

The supervisor gathers what has and has not been checked before an approval. The stress test looks for what
would change the answer. Negotiation points are for the buyer; the suggested wording never mentions rivals.
"""
from __future__ import annotations

from decimal import Decimal

from challenger_agent.challenge import criteria_fingerprint
from evidence_engine.types import CATEGORY_LABEL
from financial_engine.money import display_currency, fmt, q
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import audit, explain, workflow
from .db import Clarification, DecisionVersion, Event, Supplier
from .tracing import muted, span

TERMS = (12, 24, 36, 48, 60)


def margins(a) -> list[dict]:
    """How far the costs would have to move for each rival to draw level with the recommended supplier."""
    winner = a.decision.recommended
    if not winner or a.decision.ranking and "score" in a.decision.ranking[0]:
        return []
    lead = a.costs[winner]
    converted = {l.id for l in a.lines if l.supplier == winner and l.currency != a.base}
    foreign = sum((c.term_amount for c in lead.components.values()
                   if c.term_amount and converted.intersection(c.line_ids)), Decimal(0))
    out = []
    for name, cost in a.costs.items():
        if name == winner or name not in a.decision.eligible:
            continue
        gap = cost.known_total - lead.known_total
        if not cost.complete:
            out.append({"rival": name, "gap": None, "note": f"{name} still has unknown costs, so no margin is given."})
            continue
        percent = None if not lead.known_total else str(q(gap / lead.known_total * 100))
        note = f"{name} would draw level if {winner}'s total rose by {fmt(gap)} or {name}'s fell by the same."
        if foreign and 0 < gap <= foreign:
            note += (f" {fmt(foreign)} of {winner}'s total is converted from another currency, so a rate movement of "
                     f"{q(gap / foreign * 100)}% against you would do it.")
        out.append({"rival": name, "gap": str(q(gap)), "percent": percent, "note": note})
    return sorted(out, key=lambda m: Decimal(m["gap"]) if m["gap"] is not None else Decimal("Infinity"))


def over_other_terms(db: Session, ev: Event) -> list[dict]:
    """Run the same evidence over other contract lengths. Nothing is stored."""
    inputs = workflow._current_inputs(db, ev)
    criteria, approved = inputs["criteria"], inputs["criteria_hash"]
    out = []
    for months in sorted({*TERMS, int(criteria.get("term_months", 36))}):
        trial = {**criteria, "term_months": months}
        # Keep an approval in force for the trial, otherwise every other term would read as "criteria changed".
        hashed = criteria_fingerprint(trial) if approved == criteria_fingerprint(criteria) else approved
        with muted():
            d = workflow.compute(db, ev, inputs={**inputs, "criteria": trial, "criteria_hash": hashed}).decision
        out.append({"months": months, "state": d.state, "recommended": d.recommended})
    return out


def negotiation(a, reading: dict | None) -> list[dict]:
    months_terms = {s["supplier"]: s["terms"] for s in (reading or {}).get("suppliers", [])}
    out = []
    eligible = {s: c for s, c in a.costs.items() if s in a.decision.eligible}
    for name, cost in eligible.items():
        points = []
        for category, comp in cost.components.items():
            label = CATEGORY_LABEL.get(category, category).lower()
            if comp.term_amount is None:
                points.append({"category": category, "above_lowest": None, "source": None,
                               "ask": f"Please give one firm figure for {label} before we discuss price."})
                continue
            # Only a separately priced quote is comparable: an "included" zero says nothing about this price.
            others = [c.components[category].term_amount for s, c in eligible.items()
                      if s != name and category in c.components and c.components[category].term_amount is not None
                      and c.components[category].kind != "included"]
            line = next((l for l in a.lines if l.id in comp.line_ids and l.evidence), None)
            if others and comp.term_amount > min(others) and line:
                points.append({"category": category, "above_lowest": str(q(comp.term_amount - min(others))),
                               "above_display": fmt(comp.term_amount - min(others)),
                               "source": f"{line.evidence.document_name}: “{line.evidence.quote}”",
                               "ask": f"Can you improve your {label} price of {fmt(comp.term_amount)} over the term?"})
        points.sort(key=lambda p: -Decimal(p["above_lowest"] or 0))
        clauses = [{"label": t["label"], "quote": t["quote"], "question": t["question"]} for t in months_terms.get(name, [])]
        if points or clauses:
            out.append({"supplier": name, "points": points, "clauses": clauses})
    return out


def _check(id_: str, label: str, ok: bool | None, detail: str, required: bool = True) -> dict:
    status = "not_done" if ok is None else "pass" if ok else "attention"
    return {"id": id_, "label": label, "status": status, "detail": detail, "required": required}


def _checks(db: Session, ev: Event, dv: DecisionVersion, terms: dict) -> list[dict]:
    snap = dv.snapshot
    critical = [f["title"] for f in snap["findings"] if f["severity"] == "critical"]
    counted = [l for l in snap["lines"] if l["amount"] is not None and not l["duplicate_of"]]
    unproved = [l for l in counted if (l["evidence"] or {}).get("gate") != "passed"]
    suppliers = db.scalars(select(Supplier).where(Supplier.event_id == ev.id)).all()
    unchecked = [s.name for s in suppliers if s.eligibility not in ("confirmed", "ineligible")]
    waiting = db.scalars(select(Clarification.supplier).where(Clarification.event_id == ev.id,
                                                              Clarification.status == "sent")).all()
    unsupported = explain.problems(snap)
    try:
        replayed = workflow.replay(db, ev, dv.version)
        replay_ok, replay_detail = replayed["reproduced"], " ".join(replayed["differences"]) or "Same result from the stored inputs."
    except workflow.WorkflowError as exc:
        replay_ok, replay_detail = None, str(exc)
    log = audit.verify(db, ev.id)
    review = (snap.get("agent") or {}).get("result", {}).get("status")
    reading = terms["review"]
    unfinished = reading and [s["supplier"] for s in reading["suppliers"] if s["status"] != "completed"]
    return [
        _check("criteria", "Criteria approved", ev.criteria_hash == criteria_fingerprint(ev.criteria),
               "The current criteria must be the approved ones."),
        _check("current", "Analysis up to date", snap.get("document_manifest") == workflow._documents(db, ev),
               "Documents, suppliers, criteria and requirements match the analysis."),
        _check("recommendation", "A supplier is recommended", bool(dv.recommended), snap["decision"]["next_action"]),
        _check("citations", "Every counted figure is cited", not unproved,
               f"{len(counted) - len(unproved)} of {len(counted)} figures found at their cited place."),
        _check("challenge", "No critical finding is open", not critical, "; ".join(critical) or "None."),
        _check("explanation", "Explanation matches the figures", not unsupported,
               "Not supported: " + " ".join(unsupported) if unsupported else "Every sentence follows from the stored figures.")
        if explain.applies(snap) else
        _check("explanation", "Explanation matches the figures", None, "Not checked for weighted scoring.", required=False),
        _check("requirements", "Mandatory requirements recorded", not unchecked,
               "Not recorded for " + ", ".join(unchecked) + "." if unchecked else "Recorded for every supplier."),
        _check("replies", "No supplier reply awaited", not waiting,
               "Waiting for " + ", ".join(waiting) + "." if waiting else "None outstanding."),
        _check("replay", "Decision can be reproduced", replay_ok, replay_detail),
        _check("audit", "Audit log intact", log["valid"], log.get("detail", "Chain and signed end verified.")),
        _check("second_review", "Second review by a model", None if review is None else review == "completed",
               "Not run." if review is None else f"The review is {review}.", required=False),
        _check("contract_terms", "Contract terms read", None if reading is None else not terms["stale"] and not unfinished,
               "Not read." if reading is None else "Documents have changed since." if terms["stale"]
               else "Not fully read for " + ", ".join(unfinished) + "." if unfinished else "Read for the current documents.",
               required=False),
    ]


def outstanding_checks(db: Session, ev: Event, dv: DecisionVersion) -> list[dict]:
    """The required checks that have not passed. Approval needs none; an override records them."""
    checks = _checks(db, ev, dv, workflow.contract_terms_view(db, ev))
    return [c for c in checks if c["required"] and c["status"] != "pass"]


def pack(db: Session, ev: Event) -> dict:
    with span("agent.assurance", "AGENT", ev.id) as root:
        dv = db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id)
                        .order_by(DecisionVersion.version.desc())).first()
        if dv is None:
            return {"version": None, "ready": False, "stress": None, "negotiation": [], "checks": [
                _check("current", "Analysis up to date", False, "No analysis yet.")]}
        terms = workflow.contract_terms_view(db, ev)
        checks = _checks(db, ev, dv, terms)
        with muted():
            a = workflow.compute(db, ev)
        with display_currency(a.base):
            stress = {"margins": margins(a), "terms": over_other_terms(db, ev)}
            points = negotiation(a, None if terms["stale"] else terms["review"])
        ready = all(c["status"] == "pass" for c in checks if c["required"])
        root.set_attribute("decisionproof.ready", ready)
        root.set_attribute("decisionproof.checks_outstanding", sum(c["required"] and c["status"] != "pass" for c in checks))
        return {"version": dv.version, "ready": ready, "checks": checks, "stress": stress, "negotiation": points}
