"""The DecisionProof agent workflow: explicit state, persisted checkpoints and human approval gates.

Stages: intake -> criteria_approved -> rfq_sent -> collecting -> analysed -> clarifying -> awarded.
Each step is traced. The deterministic engine decides; the optional model may flag concerns but cannot approve.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import audit, contract_terms, investigation, llm, rates, storage
from .agent import acceptable_rewording
from . import agent
from .db import (AgentJob, Approval, Clarification, DecisionVersion, Document, Event, Supplier, TermReview, TraceSpan, User, now)
from challenger_agent.challenge import Finding, criteria_fingerprint
from decision_engine.decision import score_problems
from requirements_agent.intake import MAX_TERM_MONTHS, draft_spec, normalise_weights
from . import orchestrator
from .orchestrator import Analysis, DocInput, run
from requirements_agent.rfq import build_rfq
from evidence_engine.types import CATEGORY_LABEL
from evidence_engine.readers import Span, UnreadableDocument, read_document
from financial_engine.money import DEMO_RATES_VERSION, fmt, q, display_currency, use_rates
from .tracing import mask, muted, span

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", Path(__file__).resolve().parents[1] / "data" / "uploads"))


class WorkflowError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


# ---------------- intake and criteria ----------------

def create_event(db: Session, user: User, title: str, requirement: str, demo: bool = False) -> Event:
    with span("agent.intake", "AGENT", None, **{"decisionproof.step": "requirement_intake"}):
        try:
            spec = draft_spec(requirement)
        except ValueError as exc:
            raise WorkflowError(str(exc), 422)
        ev = Event(workspace_id=user.workspace_id, title=title.strip()[:200], requirement=requirement.strip(), spec=spec,
                   criteria=spec["criteria"], stage="intake", is_demo=1 if demo else 0)
        db.add(ev)
        db.flush()
        audit.record(db, ev.id, user.name, "event_created", {"title": ev.title, "requirements": len(spec["functional"]),
                                                              "open_questions": len(spec["questions"])})
    return ev


def update_criteria(db: Session, user: User, ev: Event, criteria: dict) -> Event:
    _serialise(db, ev)
    if ev.award and not ev.award.get("stale"):
        ev.award = {**ev.award, "stale": True}
        ev.stage = "award_stale"
        audit.record(db, ev.id, user.name, "award_marked_stale", {"trigger": "criteria_edit"})
    if ev.criteria_hash:
        # Approved criteria are versioned, never silently altered.
        ev.criteria_version += 1
        ev.criteria_hash = None
        ev.criteria_approved_by = None
        audit.record(db, ev.id, user.name, "criteria_reopened", {"version": ev.criteria_version})
    term = _validate_criteria(criteria)
    required_before = set(ev.criteria.get("mandatory", []))
    ev.criteria = {**ev.criteria, **criteria, "term_months": term}
    if set(ev.criteria.get("mandatory", [])) != required_before:
        _withdraw_confirmations(db, ev, user, "mandatory requirements changed")
    if ev.rfq_status != "draft":  # it was issued on the earlier criteria
        ev.rfq_status = "draft"
        audit.record(db, ev.id, user.name, "rfq_withdrawn", {"trigger": "criteria_edit"})
    audit.record(db, ev.id, user.name, "criteria_edited", {"criteria": ev.criteria})
    return ev


def _withdraw_confirmations(db: Session, ev: Event, user: User, why: str, supplier: str | None = None) -> None:
    """A requirements check, either way, is about one set of requirements and documents. When either changes, ask again."""
    for row in db.scalars(select(Supplier).where(Supplier.event_id == ev.id, Supplier.eligibility != "not_checked")).all():
        if supplier in (None, row.name):
            row.eligibility = "not_checked"
            audit.record(db, ev.id, user.name, "eligibility_withdrawn", {"supplier": row.name, "reason": why})


def _validate_criteria(criteria: dict) -> int:
    """Refuse anything a later analysis could not run with. Returns the term in months."""
    def bad(msg):
        return WorkflowError(msg, 422)

    if criteria.get("mode", "cost") not in ("cost", "weighted"):
        raise bad("Mode must be cost or weighted")
    try:
        normalise_weights(criteria.get("weights", {"cost": "100"}))
    except (ArithmeticError, ValueError, TypeError, AttributeError):
        raise bad("Weights must be non-negative numbers and not all zero")
    problems = score_problems(criteria.get("scores") or {})
    if problems:
        raise bad(". ".join(problems))
    try:
        term = int(criteria.get("term_months", 36))
    except (ValueError, TypeError):
        raise bad("Term must be a whole number of months")
    if not 1 <= term <= MAX_TERM_MONTHS:
        raise bad(f"Term must be between 1 and {MAX_TERM_MONTHS} months")
    known = rates.current()[1]
    if criteria.get("base_currency", "GBP") not in known:
        raise bad("The currency must be one of " + ", ".join(sorted(known)))
    required = criteria.get("required_cost_categories", [])
    if not isinstance(required, list) or any(c not in CATEGORY_LABEL for c in required):
        raise bad("Required costs must be a list of known cost types")
    return term


def approve_criteria(db: Session, user: User, ev: Event) -> Event:
    _serialise(db, ev)
    with span("gate.criteria_approval", "GUARDRAIL", ev.id, **{"decisionproof.actor_role": user.role}):
        ev.criteria_hash = criteria_fingerprint(ev.criteria)
        ev.criteria_approved_by = user.name
        ev.rfq = build_rfq(ev.title, ev.requirement, ev.spec, ev.criteria)
        ev.stage = "criteria_approved"
        db.add(Approval(event_id=ev.id, gate="criteria", outcome="approved", actor=user.name, role=user.role,
                        ref=f"v{ev.criteria_version}:{ev.criteria_hash}"))
        audit.record(db, ev.id, user.name, "criteria_approved", {"version": ev.criteria_version, "fingerprint": ev.criteria_hash})
    return ev


def approve_rfq(db: Session, user: User, ev: Event, edited_markdown: str | None = None) -> Event:
    _serialise(db, ev)
    if not ev.criteria_hash:
        raise WorkflowError("Approve the evaluation criteria first", 409)
    if ev.award and not ev.award.get("stale"):
        raise WorkflowError("This purchase already has an award decision", 409)
    if edited_markdown:
        ev.rfq = {**(ev.rfq or {}), "markdown": edited_markdown[:50000]}
    ev.rfq_status = "sent"
    ev.stage = "collecting"
    db.add(Approval(event_id=ev.id, gate="rfq", outcome="approved", actor=user.name, role=user.role))
    sups = db.scalars(select(Supplier).where(Supplier.event_id == ev.id)).all()
    audit.record(db, ev.id, user.name, "rfq_sent_sandbox",
                 {"recipients": [s.name for s in sups], "note": "Sandbox only. No external message was sent.",
                  "text_sha256": hashlib.sha256((ev.rfq or {}).get("markdown", "").encode()).hexdigest()})
    return ev


# ---------------- documents ----------------

def add_supplier(db: Session, ev: Event, name: str, organisation: str = "") -> Supplier:
    name = name.strip()[:120]
    if not name:
        raise WorkflowError("Supplier name is required")
    existing = db.scalars(select(Supplier).where(Supplier.event_id == ev.id, Supplier.name == name)).first()
    if existing:
        return existing
    _serialise(db, ev)
    if ev.award and not ev.award.get("stale"):
        ev.award = {**ev.award, "stale": True}
        ev.stage = "award_stale"
        audit.record(db, ev.id, "system", "award_marked_stale", {"trigger": "supplier_added"})
    s = Supplier(event_id=ev.id, name=name, organisation=organisation[:160])
    db.add(s)
    db.flush()
    return s


def _serialise(db, ev):
    # Acquire the same event write lock for uploads, analysis and award, including SQLite.
    from sqlalchemy import update
    db.flush()
    db.execute(update(Event).where(Event.id == ev.id).values(stage=Event.stage))
    db.refresh(ev)


def _documents(db, ev):
    manifest = {
        "criteria_version": ev.criteria_version,
        "approved": ev.criteria_hash,
        "current": criteria_fingerprint(ev.criteria),
        "suppliers": list(db.scalars(select(Supplier.name).where(Supplier.event_id == ev.id).order_by(Supplier.id))),
        "eligibility": [list(x) for x in db.execute(select(Supplier.name, Supplier.eligibility)
                                                     .where(Supplier.event_id == ev.id).order_by(Supplier.id))],
        "documents": [[d.id, d.sha256] for d in db.execute(
            select(Document.id, Document.sha256).where(Document.event_id == ev.id).order_by(Document.id))],
    }
    version, table = rates.current()
    if version != DEMO_RATES_VERSION:  # new approved rates make an analysis out of date
        manifest["rates"] = {"version": version, **{k: str(v) for k, v in table.items()}}
    return manifest


def _terms_manifest(db: Session, ev: Event) -> str:
    current = _documents(db, ev)
    return _digest([current["suppliers"], current["documents"]])


def terms_available() -> bool:
    return llm.PROVIDER == "anthropic" and llm.available()


def contract_terms_view(db: Session, ev: Event) -> dict:
    row = db.get(TermReview, ev.id)
    return {"available": terms_available(),
            "review": None if row is None else {**row.result, "created_by": row.created_by,
                                                "created_at": row.created_at.isoformat()},
            "stale": row is not None and row.manifest != _terms_manifest(db, ev)}


def read_contract_terms(db: Session, user: User, ev: Event) -> dict:
    """Run the contract terms agent. The event is not locked: nothing it writes feeds the decision."""
    if not terms_available():
        raise WorkflowError("Set LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY to read contract terms", 409)
    manifest = _terms_manifest(db, ev)
    docs, _ = _inputs(db, ev)
    names = {s.name: s.organisation for s in
             db.scalars(select(Supplier).where(Supplier.event_id == ev.id).order_by(Supplier.id)).all()}
    suppliers = contract_terms.review(docs, agent.make_client(), ev.id, names)
    result = {"model": llm.MODEL, "suppliers": suppliers}
    db.merge(TermReview(event_id=ev.id, manifest=manifest, result=result, created_by=user.name, created_at=now()))
    audit.record(db, ev.id, user.name, "contract_terms_read",
                 {"terms": sum(len(s["terms"]) for s in suppliers),
                  "incomplete": [s["supplier"] for s in suppliers if s["status"] != "completed"]})
    return contract_terms_view(db, ev)


def add_document(db: Session, user: User, ev: Event, supplier: str, filename: str, data: bytes, source: str = "upload",
                 context: dict | None = None) -> Document:
    if not db.scalars(select(Supplier).where(Supplier.event_id == ev.id, Supplier.name == supplier)).first():
        raise WorkflowError("Unknown supplier for this event", 404)
    _serialise(db, ev)
    safe = "".join(ch for ch in os.path.basename(filename) if ch.isalnum() or ch in "._- ")[:180] or "document"
    digest = hashlib.sha256(data).hexdigest()
    dup = db.scalars(select(Document).where(Document.event_id == ev.id, Document.supplier == supplier, Document.sha256 == digest)).first()
    if dup:
        audit.record(db, ev.id, user.name, "duplicate_document_ignored", {"document": safe, "same_as": dup.name})
        return dup
    version = (db.scalar(select(func.max(Document.version)).where(Document.event_id == ev.id, Document.supplier == supplier)) or 0) + 1
    folder = UPLOAD_DIR / f"w{ev.workspace_id}" / f"e{ev.id}"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest[:16]}_{safe}"
    with span("tool.read_document", "TOOL", ev.id, **{"decisionproof.document": mask(safe), "decisionproof.supplier": mask(supplier),
                                                      "decisionproof.bytes": len(data)}) as sp:
        try:
            res = read_document(safe, data)
            status, err, spans_json, pages, warns = "processed", None, [s.__dict__ for s in res.spans], res.pages, res.warnings
            sp.set_attribute("decisionproof.spans", len(res.spans))
        except UnreadableDocument as exc:
            status, err, spans_json, pages, warns = "unreadable", str(exc), None, 0, []
            sp.set_attribute("decisionproof.error_category", "unreadable_document")
    path = storage.write_document(path, data, ev.workspace_id, ev.id, digest)  # sealed with Tink AEAD
    doc = Document(event_id=ev.id, supplier=supplier, name=safe, version=version, sha256=digest, size=len(data),
                   path=str(path), status=status, error=err, pages=pages, spans=spans_json, warnings=warns,
                   source=source, uploaded_by=user.name, context=context)
    db.add(doc)
    db.flush()
    # A reply to our own question answers that question only; anything else may change the offer.
    if not (context or {}).get("clarification"):
        _withdraw_confirmations(db, ev, user, "new document", supplier)
    if ev.award and not ev.award.get("stale"):
        ev.award = {**ev.award, "stale": True, "stale_since_version": ev.award["decision_version"] + 1}
        ev.stage = "award_stale"
        audit.record(db, ev.id, "system", "award_marked_stale",
                     {"awarded_on_version": ev.award["decision_version"], "trigger": "document_added", "document_id": doc.id})
    audit.record(db, ev.id, user.name, "document_added", {"document": safe, "supplier": supplier, "version": version,
                                                          "status": status, "sha256": digest[:16]})
    return doc


# ---------------- analysis ----------------

def _inputs(db: Session, ev: Event) -> tuple[list[DocInput], list[str]]:
    docs = db.scalars(select(Document).where(Document.event_id == ev.id).order_by(Document.id)).all()
    sups = [s.name for s in db.scalars(select(Supplier).where(Supplier.event_id == ev.id).order_by(Supplier.id)).all()]
    ins = []
    for d in docs:
        spans = None if d.spans is None else [Span(**s) for s in d.spans]
        ins.append(DocInput(str(d.id), d.name, d.supplier, d.version, spans, d.error, (d.context or {}).get("categories", [])))
    return ins, sups


def _current_inputs(db: Session, ev: Event) -> dict:
    """Everything besides the documents that a decision depends on. Stored with each version."""
    version, table = rates.current()
    return {"rates_version": version,"criteria": ev.criteria, "criteria_hash": ev.criteria_hash,
            "eligibility": {s.name: s.eligibility for s in db.scalars(select(Supplier).where(Supplier.event_id == ev.id)).all()},
            "engine_version": orchestrator.ENGINE_VERSION, "rates": {k: str(v) for k, v in table.items()}}


def compute(db: Session, ev: Event, overrides: dict[str, Decimal] | None = None, inputs: dict | None = None,
            manifest: dict | None = None) -> Analysis:
    docs, sups = _inputs(db, ev)
    if manifest is not None:  # a replay uses the suppliers and documents of that version
        wanted = {d[0] for d in manifest["documents"]}
        docs, sups = [d for d in docs if int(d.id) in wanted], manifest["suppliers"]
    inputs = inputs or _current_inputs(db, ev)
    c, criteria_hash = inputs["criteria"], inputs["criteria_hash"]
    elig = inputs["eligibility"]
    weights = normalise_weights(c.get("weights", {})) if c.get("mode") == "weighted" else None
    scores = {k: {kk: Decimal(str(vv)) for kk, vv in v.items()} for k, v in (c.get("scores") or {}).items()}
    version = inputs.get("rates_version", DEMO_RATES_VERSION)
    with use_rates(version, inputs["rates"]):
      a = run(docs, sups, int(c.get("term_months", 36)), c.get("base_currency", "GBP"), c.get("required_cost_categories"),
            elig, overrides, criteria_hash, criteria_fingerprint(c) if criteria_hash else None,
            c.get("mode", "cost"), weights, scores, event_id=ev.id, firm_only=True)
    _flag_unchecked_requirements(a, sups, elig)
    a.rates_version = version
    a.criteria_approved = bool(criteria_hash)
    if not criteria_hash and a.decision.state == "verified_recommendation":
        a.decision.state = "conditional_recommendation"
        a.decision.explanation += " The evaluation criteria have not been approved yet."
        a.decision.next_action = "Approve the evaluation criteria."
    return a


def _flag_unchecked_requirements(a: Analysis, suppliers: list[str], eligibility: dict[str, str]) -> None:
    """The engine compares cost. Whether a supplier meets the requirements is only known if a person recorded it."""
    open_ = [s for s in suppliers if eligibility.get(s) not in ("confirmed", "ineligible")]
    if not open_:
        return
    text = f"Mandatory requirements have not been confirmed for {', '.join(open_)}."
    a.decision.headline_findings.insert(0, "This is a cost comparison only. " + text)
    a.findings.append(Finding("requirements_not_checked", "major", "Requirements not checked", text, None, [],
                              "eligibility record"))


def set_eligibility(db: Session, user: User, ev: Event, supplier: str, eligibility: str, note: str) -> None:
    if eligibility not in ("confirmed", "ineligible", "unclear", "not_checked"):
        raise WorkflowError("Choose confirmed, ineligible, unclear or not_checked", 422)
    _serialise(db, ev)
    row = db.scalars(select(Supplier).where(Supplier.event_id == ev.id, Supplier.name == supplier)).first()
    if not row:
        raise WorkflowError("Unknown supplier for this event", 404)
    row.eligibility = eligibility
    audit.record(db, ev.id, user.name, "eligibility_recorded",
                 {"supplier": supplier, "eligibility": eligibility, "note": note})
    db.flush()
    if db.scalars(select(DecisionVersion.id).where(DecisionVersion.event_id == ev.id)).first():
        analyse(db, user, ev, f"Eligibility recorded for {supplier}")  # marks an earlier award as stale


def snapshot(a: Analysis) -> dict:
    with display_currency(a.base):
        return _snapshot(a)


def _snapshot(a: Analysis) -> dict:
    return {
        "decision": a.decision.to_dict(),
        "suppliers": {s: {"known_total": str(q(sc.known_total)), "display": fmt(sc.known_total), "complete": sc.complete,
                          "unknowns": sc.unknowns, "assumptions": sc.assumptions, "notes": sc.notes,
                          "headline": None if sc.headline is None else str(q(sc.headline)),
                          "optional_total": str(q(sc.optional_total)),
                          "components": {c: comp.to_dict() for c, comp in sc.components.items()}}
                      for s, sc in a.costs.items()},
        "lines": [{"id": l.id, "supplier": l.supplier, "category": l.category, "label": CATEGORY_LABEL.get(l.category, l.category),
                   "pricing": asdict(l.pricing) if l.pricing else None,
                   "basis": l.basis, "amount": None if l.amount is None else str(l.amount), "currency": l.currency,
                   "qualifiers": l.qualifiers, "status": l.status, "note": l.note, "duplicate_of": l.duplicate_of,
                   "evidence": l.evidence.to_dict() if l.evidence else None} for l in a.lines],
        "findings": [f.to_dict() for f in a.findings],
        "questions": a.questions,
        "injections": a.injections,
        "notes": a.notes,
        "rates_version": a.rates_version or DEMO_RATES_VERSION,
        "base_currency": a.base,
        "criteria_approved": a.criteria_approved,
    }


def _explain_change(prev: dict | None, cur: dict) -> list[str]:
    if not prev:
        return ["First analysis of the supplier documents."]
    out = []
    pd, cd = prev["decision"], cur["decision"]
    for s, sc in cur["suppliers"].items():
        ps = prev["suppliers"].get(s)
        if not ps:
            out.append(f"{s} was added to the comparison.")
            continue
        for c, comp in sc["components"].items():
            pc = ps["components"].get(c)
            if pc and pc["term_amount"] != comp["term_amount"]:
                was = "unknown" if pc["term_amount"] is None else fmt(Decimal(pc["term_amount"]))
                now_ = "unknown" if comp["term_amount"] is None else fmt(Decimal(comp["term_amount"]))
                out.append(f"{s} {comp['label'].lower()} changed from {was} to {now_}.")
        if ps["known_total"] != sc["known_total"] or ps["complete"] != sc["complete"]:
            out.append(f"{s} total is now {sc['display']}{'' if sc['complete'] else ' plus unknown costs'}.")
    if pd["state"] != cd["state"]:
        out.append(f"Decision status changed from {pd['state_label'].lower()} to {cd['state_label'].lower()}.")
    if pd.get("recommended") != cd.get("recommended"):
        out.append(f"Recommendation changed from {pd.get('recommended') or 'none'} to {cd.get('recommended') or 'none'}.")
    out.append(cd["explanation"])
    return out


def _base_currency(ev: Event) -> str:
    return ev.criteria.get("base_currency", "GBP")


def _answers(db: Session, ev: Event) -> list[dict]:
    return [{"supplier": c.supplier, "category": ",".join(c.detail.get("categories", [])),
             "question": c.question, "response": c.response}
            for c in db.scalars(select(Clarification).where(Clarification.event_id == ev.id,
                                                            Clarification.status == "answered")
                                .order_by(Clarification.id)).all()]


def _digest(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()


def _agent_review(db: Session, ev: Event, a: Analysis, prev: DecisionVersion | None) -> dict | None:
    """Run the agent or reuse its stored result. A stored hold outlives the agent being switched off."""
    history = _answers(db, ev)
    evidence = _digest(_documents(db, ev), ev.criteria_hash, criteria_fingerprint(ev.criteria), history)
    stored = (prev.snapshot.get("agent") if prev else None) or {}
    if os.getenv("DP_AGENT") == "1" and llm.PROVIDER == "anthropic" and llm.available():
        key = _digest(evidence, llm.MODEL)
        if stored.get("key") == key and stored["result"]["status"] != "incomplete":  # a failed review is retried
            result = agent.AgentResult(**stored["result"])
        else:
            docs, _ = _inputs(db, ev)
            names = {s.name: s.organisation for s in db.scalars(select(Supplier).where(Supplier.event_id == ev.id)).all()}
            result = agent.investigate(a, docs, int(ev.criteria.get("term_months", 36)), ev.id,
                                       agent.make_client(), history, names)
    elif stored.get("evidence") == evidence:
        key, result = stored["key"], agent.AgentResult(**stored["result"])
    elif stored and (stored["result"]["concerns"] or stored["result"]["status"] == "incomplete"):
        # The evidence moved on but nobody has looked again, so the earlier doubt still stands.
        agent.keep_hold(a)
        return stored
    else:
        return None
    agent.apply(a, result)
    return {"key": key, "evidence": evidence, "result": asdict(result)}


def analyse(db: Session, user: User, ev: Event, trigger: str) -> DecisionVersion:
    with use_rates(*rates.current()):  # one table for the whole analysis, even if the file changes during it
        return _analyse(db, user, ev, trigger)


def _analyse(db: Session, user: User, ev: Event, trigger: str) -> DecisionVersion:
    with span("agent.analyse", "AGENT", ev.id, **{"decisionproof.trigger": mask(trigger)}) as root:
        _serialise(db, ev)
        a = compute(db, ev)
        prev = db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id).order_by(DecisionVersion.version.desc())).first()
        review = _agent_review(db, ev, a, prev)
        if review is None and os.getenv("DP_MODEL_REVIEW") == "1":
            investigation.investigate(a, int(ev.criteria.get("term_months", 36)), ev.id, llm.complete)
        snap = snapshot(a)
        if review:
            snap["agent"] = review
        snap["pricing_policy"] = "firm_only"
        snap["inputs"] = _current_inputs(db, ev)
        snap["document_manifest"] = _documents(db, ev)
        with display_currency(_base_currency(ev)):
            changes = _explain_change(prev.snapshot if prev else None, snap)
        root.set_attribute("decisionproof.state", a.decision.state)
        root.set_attribute("decisionproof.recommended", mask(a.decision.recommended or "none"))
        if prev and prev.snapshot == json.loads(json.dumps(snap)):  # stored as JSON: compare like with like
            _sync_clarifications(db, ev, a)  # an identical reply changes no document but still needs a follow-up
            return prev
        dv = DecisionVersion(event_id=ev.id, version=(prev.version + 1) if prev else 1, trigger=trigger[:200],
                             state=a.decision.state, recommended=a.decision.recommended, snapshot=snap, change_summary=changes)
        db.add(dv)
        if prev and (prev.state != dv.state or prev.recommended != dv.recommended):
            with span("decision.changed", "CHAIN", ev.id, **{"decisionproof.from_state": prev.state, "decisionproof.to_state": dv.state}):
                pass
        ev.stage = "award_stale" if ev.award and ev.award.get("stale") else "analysed"
        if ev.award and not ev.award.get("stale"):
            # Material evidence changed after the award: the approval no longer covers the current decision.
            ev.award = {**ev.award, "stale": True, "stale_since_version": dv.version}
            ev.stage = "award_stale"
            with span("gate.award_marked_stale", "GUARDRAIL", ev.id, **{"decisionproof.decision_version": dv.version}):
                audit.record(db, ev.id, "system", "award_marked_stale",
                             {"awarded_on_version": ev.award["decision_version"], "new_version": dv.version, "trigger": trigger})
        _sync_clarifications(db, ev, a)
        audit.record(db, ev.id, user.name, "analysis_completed",
                     {"version": dv.version, "state": dv.state, "recommended": dv.recommended, "trigger": trigger})
        db.flush()
    return dv


def replay(db: Session, ev: Event, version: int) -> dict:
    """Run a stored version again from its recorded inputs and say whether the answer is the same."""
    dv = db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id, DecisionVersion.version == version)).first()
    if not dv:
        raise WorkflowError("No such version", 404)
    stored, manifest = dv.snapshot.get("inputs"), dv.snapshot.get("document_manifest")
    if not stored or not manifest:
        raise WorkflowError("This version was made before inputs were recorded, so it cannot be replayed", 409)
    differences = []
    if stored["engine_version"] != orchestrator.ENGINE_VERSION:
        differences.append(f"The engine has changed since ({stored['engine_version']} then, {orchestrator.ENGINE_VERSION} now).")
    present = {d[0]: d[1] for d in _documents(db, ev)["documents"]}
    if any(present.get(i) != sha for i, sha in manifest["documents"]):
        differences.append("A document used then is no longer available.")
    with muted():
        a = compute(db, ev, inputs=stored, manifest=manifest)
    if dv.snapshot.get("agent"):  # the model is not called again: its recorded result is applied
        agent.apply(a, agent.AgentResult(**dv.snapshot["agent"]["result"]))
    if (a.decision.state, a.decision.recommended) != (dv.state, dv.recommended):
        differences.append(f"The result is now {a.decision.state} ({a.decision.recommended or 'no recommendation'}); "
                           f"it was {dv.state} ({dv.recommended or 'no recommendation'}).")
    totals = {s: str(q(sc.known_total)) for s, sc in a.costs.items()}
    if totals != {s: x["known_total"] for s, x in dv.snapshot["suppliers"].items()}:
        differences.append("One or more supplier totals differ.")
    return {"version": version, "reproduced": not differences, "differences": differences}


def whatif(db: Session, ev: Event, overrides: dict[str, str]) -> dict:
    vals = _validate_overrides(overrides)
    with muted():
        a = compute(db, ev, vals)
    snap = snapshot(a)
    return {"decision": snap["decision"], "suppliers": snap["suppliers"], "hypothetical": True,
            "note": "What-if values are not evidence and are never saved."}


def _validate_overrides(overrides: dict[str, str]) -> dict[str, Decimal]:
    vals = {}
    for k, v in overrides.items():
        if not isinstance(k, str) or k.count("::") != 1 or not all(part.strip() for part in k.split("::")):
            raise WorkflowError(f"{k}: use the form 'Supplier name::cost'")
        try:
            d = Decimal(str(v))
        except Exception:
            raise WorkflowError(f"{k}: not a number")
        if not d.is_finite() or d < 0:
            raise WorkflowError(f"{k}: must be zero or more")
        if d > Decimal("1e12"):
            raise WorkflowError(f"{k}: too large")
        vals[k] = d
    return vals


def sensitivity(db: Session, ev: Event, points: int = 21) -> dict:
    """Ranking crossover for each gap that can change the winner, computed by running the engine at each value.

    Nothing is stored; every point is a hypothetical run of the same pipeline.
    """
    out = []
    with muted():
        base = compute(db, ev)
        for t in base.decision.thresholds:
            if not (t.can_change_winner and t.kind == "unknown" and t.value is not None and len(t.categories) == 1):
                continue
            key = f"{t.supplier}::{t.categories[0]}"
            top = max(t.value * 2, Decimal(1000))
            series = []
            for i in range(points):
                x = (top * i / (points - 1)).quantize(Decimal("0.01"))
                a = run_hypothetical(db, ev, {key: x})
                series.append({"value": str(x), "recommended": a.decision.recommended, "state": a.decision.state,
                               "totals": {s: str(q(c.known_total)) for s, c in a.costs.items() if c.complete}})
            out.append({"supplier": t.supplier, "category": t.categories[0], "label": t.to_dict()["labels"][0],
                        "threshold": str(t.value), "threshold_display": fmt(t.value, base.base), "rival": t.rival, "key": key, "series": series})
    return {"curves": out, "hypothetical": True, "note": "Each point is a what-if run of the engine. Nothing is saved."}


def run_hypothetical(db: Session, ev: Event, overrides: dict[str, Decimal]) -> Analysis:
    return compute(db, ev, overrides)


def compare_scenarios(db: Session, ev: Event, scenarios: list[dict]) -> list[dict]:
    if not 1 <= len(scenarios) <= 6:
        raise WorkflowError("Compare between one and six scenarios")
    out = []
    for sc in scenarios:
        name = str(sc.get("name", "Scenario"))[:60]
        vals = _validate_overrides(sc.get("overrides") or {})
        with muted():
            a = compute(db, ev, vals or None)
        out.append({"name": name, "overrides": {k: str(v) for k, v in vals.items()}, "state": a.decision.state,
                    "state_label": a.decision.to_dict()["state_label"], "recommended": a.decision.recommended,
                    "explanation": a.decision.explanation,
                    "totals": {s: fmt(c.known_total, a.base) + ("" if c.complete else " + unknown") for s, c in a.costs.items()}})
    return out


def delete_event(db: Session, user: User, ev: Event) -> None:
    """Remove an event's documents (files and rows) and analysis. The audit chain keeps a deletion record."""
    if user.role != "buyer":
        raise WorkflowError("Only a buyer can delete an event", 403)
    import shutil

    folder = UPLOAD_DIR / f"w{ev.workspace_id}" / f"e{ev.id}"
    _serialise(db, ev)
    for model in (AgentJob, Clarification, DecisionVersion, TermReview, Document, Supplier, Approval, TraceSpan):
        for row in db.scalars(select(model).where(model.event_id == ev.id)).all():
            db.delete(row)
    db.flush()
    audit.record(db, ev.id, user.name, "event_deleted", {"title": ev.title, "note": "Documents, analyses and approvals removed."})
    db.delete(ev)
    try:
        shutil.rmtree(folder)
    except FileNotFoundError:
        if folder.exists():
            raise WorkflowError("Document deletion incomplete. Retry.", 500)
    except OSError as exc:
        raise WorkflowError("Document deletion incomplete. Retry.", 500) from exc


def _sync_clarifications(db: Session, ev: Event, a: Analysis) -> None:
    existing = {c.key: c for c in db.scalars(select(Clarification).where(Clarification.event_id == ev.id)).all()}
    live = set()
    for qn in a.questions:
        if not qn["ask"]:
            continue
        key = f"{qn['supplier']}::{','.join(qn['categories']) or qn['impact']}"
        live.add(key)
        if key in existing:
            c = existing[key]
            if c.status == "draft":
                c.detail = qn
                if qn.get("drafted_by") == "agent":
                    c.question, c.detail = qn["question"][:2000], {**qn, "wording": "agent draft, checked"}
                continue
            if c.status in ("sent", "rejected"):
                continue
            # Answered, but the answer did not settle it (a range, a condition, a unit rate): ask again.
            waiting = [k for k, x in existing.items() if k.split("#")[0] == key and x.status in ("draft", "sent")]
            if waiting:  # a follow-up is already open; do not add another on each re-analysis
                live.update(waiting)
                continue
            n = sum(1 for k in existing if k.split("#")[0] == key) + 1
            key = f"{key}#{n}"
            live.add(key)
            if key in existing:
                continue
            qn = {**qn, "why": "The previous answer did not give one firm price. " + qn.get("why", "")}
        text = qn["question"]
        drafted = qn.get("drafted_by") == "agent"  # already checked; rewording it would add a second model call
        polished = None if drafted else llm.complete("Rewrite this supplier clarification question in plain, polite British English. Keep every fact. Reply with the question only.",
                                text, ev.id, "draft_clarification")
        question, source = text, "agent draft, checked" if drafted else "template"
        if polished is not None:
            ok, why = acceptable_rewording(text, polished)
            if ok:
                question, source = polished.strip(), "model wording, checked"
            else:
                with span("guardrail.model_output_rejected", "GUARDRAIL", ev.id, **{"decisionproof.reason": why}):
                    audit.record(db, ev.id, "system", "model_output_rejected", {"purpose": "draft_clarification", "reason": why})
        db.add(Clarification(event_id=ev.id, supplier=qn["supplier"], key=key, detail={**qn, "wording": source},
                             question=question[:2000]))
    for key, c in existing.items():
        if key not in live and c.status == "draft":
            c.status = "withdrawn"


# ---------------- clarification and supplier sandbox ----------------

def decide_clarification(db: Session, user: User, c: Clarification, action: str, text: str | None) -> Clarification:
    if c.status != "draft":
        raise WorkflowError(f"This clarification is already {c.status}", 409)
    if action == "approve":
        if text:
            c.question = text.strip()[:2000]
        c.status = "sent"
        c.approved_by = user.name
        db.add(Approval(event_id=c.event_id, gate="clarification", outcome="approved", actor=user.name, role=user.role, ref=str(c.id)))
        audit.record(db, c.event_id, user.name, "clarification_sent_sandbox",
                     {"to": c.supplier, "question": c.question, "shared_with_all_bidders": True,
                      "note": "Sandbox only. No external message was sent."})
    elif action == "reject":
        c.status = "rejected"
        db.add(Approval(event_id=c.event_id, gate="clarification", outcome="rejected", actor=user.name, role=user.role, ref=str(c.id)))
        audit.record(db, c.event_id, user.name, "clarification_rejected", {"id": c.id})
    else:
        raise WorkflowError("Unknown action")
    c.updated_at = now()
    return c


def supplier_reply(db: Session, user: User, c: Clarification, text: str) -> DecisionVersion:
    if user.role != "supplier" or user.supplier_name != c.supplier:
        raise WorkflowError("Only the addressed supplier can answer this clarification", 403)
    ev = db.get(Event, c.event_id)
    _serialise(db, ev)
    db.refresh(c)
    if c.status != "sent":
        raise WorkflowError("This clarification is not awaiting an answer", 409)
    text = text.strip()
    if not text or len(text) > 5000:
        raise WorkflowError("Reply must be between 1 and 5,000 characters")
    with span("tool.receive_supplier_reply", "TOOL", ev.id, **{"decisionproof.supplier": mask(c.supplier)}):
        doc = add_document(db, user, ev, c.supplier, f"clarification_{c.id}_reply_{c.supplier.replace(' ', '_')}.txt",
                           text.encode(), source="sandbox_reply",
                           context={"categories": c.detail.get("categories", []), "clarification": c.id})
    c.status, c.response, c.response_document_id, c.updated_at = "answered", text, doc.id, now()
    audit.record(db, ev.id, user.name, "clarification_answered", {"id": c.id, "document": doc.name})
    return analyse(db, user, ev, f"{c.supplier} answered a clarification")


# ---------------- award ----------------

def award(db: Session, user: User, ev: Event, action: str, version: int, supplier: str | None, reason: str | None) -> Event:
    if user.role not in ("approver",):
        raise WorkflowError("Only an approver can decide the award", 403)
    _serialise(db, ev)
    latest = db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id).order_by(DecisionVersion.version.desc())).first()
    if not latest:
        raise WorkflowError("Analyse the supplier documents first", 409)
    if not ev.criteria_hash or latest.snapshot.get("document_manifest") != _documents(db, ev):
        raise WorkflowError("Evidence changed or the previous decision predates evidence tracking. Analyse again.", 409)
    if latest.version != version:
        raise WorkflowError("The decision changed since you opened it. Review the latest version.", 409)
    if ev.award and not ev.award.get("stale"):
        raise WorkflowError("This event already has a recorded decision", 409)
    reason = (reason or "").strip()
    state = latest.state
    if action in ("approve", "override") and not audit.verify(db, ev.id)["valid"]:
        raise WorkflowError("The audit log does not verify, so nothing can be approved. An auditor needs to look at it.", 409)
    from .assurance import outstanding_checks  # assurance reads this module

    outstanding = outstanding_checks(db, ev, latest) if action != "reject" else []
    if action == "approve":
        if any(f.get("severity") == "critical" for f in latest.snapshot["findings"]):
            raise WorkflowError("Resolve critical findings before approval.", 409)
        if any(l["status"] == "assumed" for l in latest.snapshot["lines"]):
            raise WorkflowError("Confirm estimated charges or document a human override.", 409)
        if state not in ("verified_recommendation", "conditional_recommendation", "decision_sensitive") or not latest.recommended:
            raise WorkflowError("There is no justified recommendation to approve. Override with a reason, or resolve the open questions.", 409)
        if outstanding:
            raise WorkflowError("Not ready for approval: " + " ".join(f"{c['label']}: {c['detail']}" for c in outstanding)
                                + " Resolve these, or override with a recorded reason.", 409)
        chosen, outcome = latest.recommended, "approved"
    elif action == "override":
        if len(reason) < 15:
            raise WorkflowError("An override needs a reason of at least 15 characters", 422)
        if supplier not in latest.snapshot["suppliers"]:
            raise WorkflowError("Choose one of the suppliers in this event", 422)
        chosen, outcome = supplier, "override"
    elif action == "reject":
        if len(reason) < 15:
            raise WorkflowError("A rejection needs a reason of at least 15 characters", 422)
        chosen, outcome = None, "rejected"
    else:
        raise WorkflowError("Unknown action")
    # Atomic claim: a conditional update succeeds for exactly one concurrent request per decision version.
    from sqlalchemy import or_, update

    claimed = db.execute(update(Event).where(Event.id == ev.id, or_(Event.award_version.is_(None), Event.award_version < version))
                         .values(award_version=version)).rowcount
    if claimed != 1:
        raise WorkflowError("This event already has a recorded decision", 409)
    ev.award = {"outcome": outcome, "supplier": chosen, "reason": reason or None, "by": user.name, "role": user.role,
                "decision_version": version, "state_at_decision": state, "at": now().isoformat(),
                # What the approver decided in spite of, kept with the decision.
                "open_findings": [{k: f.get(k) for k in ("code", "severity", "supplier", "title", "detail")}
                                  for f in latest.snapshot["findings"] if f.get("severity") in ("critical", "major")],
                "outstanding": [c["label"] for c in outstanding]}
    ev.stage = "awarded" if outcome != "rejected" else "rejected"
    db.add(Approval(event_id=ev.id, gate="award", outcome=outcome, reason=reason or None, actor=user.name, role=user.role,
                    ref=f"decision v{version}"))
    with span("gate.award", "GUARDRAIL", ev.id, **{"decisionproof.outcome": outcome, "decisionproof.state": state}):
        audit.record(db, ev.id, user.name, f"award_{outcome}", ev.award)
    return ev
