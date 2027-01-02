from __future__ import annotations

import hashlib
import io
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from . import assurance, audit, llm, rates, seed, tracing, workflow
from .db import (AgentJob, SignInFailure, LocalProfile, Workspace, Approval, AuditEntry, Clarification, DecisionVersion, Document, Event, SessionLocal, SessionToken,
                 Supplier, TraceSpan, User, init_db)
from requirements_agent.rfq import rfq_docx
from evidence_engine.readers import MAX_BYTES

ROOT = Path(__file__).resolve().parents[3]
SESSION_TTL = timedelta(hours=int(os.getenv("SESSION_TTL_HOURS", "12")))
app = FastAPI(title="DecisionProof AI", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
                   allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.exception_handler(workflow.WorkflowError)
async def wf_error(_: Request, exc: workflow.WorkflowError):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(Exception)
async def any_error(_: Request, exc: Exception):  # never leak internals
    return JSONResponse({"detail": "Something went wrong. The error was recorded."}, status_code=500)


@app.on_event("startup")
def _startup():
    init_db()
    rates.current()  # a rates file that cannot be used stops the start, not a buyer's analysis later
    tracing.setup()
    with SessionLocal() as db:
        seed.ensure_demo(db)
        db.commit()


def get_db():
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
        tracing.flush()


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in required")
    h = hashlib.sha256(auth[7:].strip().encode()).hexdigest()
    tok = db.get(SessionToken, h)
    if not tok:
        raise HTTPException(401, "Session expired")
    created = tok.created_at if tok.created_at.tzinfo else tok.created_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created > SESSION_TTL:
        db.delete(tok)
        raise HTTPException(401, "Session expired")
    return db.get(User, tok.user_id)


def need(user: User, *roles: str):
    if user.role not in roles:
        raise HTTPException(403, "Your role cannot do this")


def event_for(db: Session, user: User, event_id: int) -> Event:
    ev = db.get(Event, event_id)
    if not ev or ev.workspace_id != user.workspace_id or user.role == "supplier":
        raise HTTPException(404, "Not found")  # same answer for absent and forbidden
    return ev


def latest_version(db: Session, ev: Event):
    return db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id).order_by(DecisionVersion.version.desc())).first()


# ---------------- auth (demonstration sign-in) ----------------

# "true" for anyone, "false" for no one. Unset means this computer only, so a hosted copy is not left open.
DEMO_SIGN_IN = os.getenv("DEMO_SIGN_IN", "local").strip().lower()
_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def _password_digest(password: str, salt: str) -> str:
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=3, maxmem=96*1024*1024).hex()


def _local_accounts() -> bool:
    """Set on its own with LOCAL_ACCOUNTS. Unset, switching demonstration sign-in off still switches these off."""
    chosen = os.getenv("LOCAL_ACCOUNTS", "").strip().lower()
    return chosen == "true" if chosen in ("true", "false") else DEMO_SIGN_IN != "false"


def _failed_recently(username: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(SignInFailure)
                         .where(SignInFailure.username == username, SignInFailure.at > time.time() - 60))


def _record_failure(username: str) -> None:
    with SessionLocal() as db:  # committed at once: the request it belongs to is about to fail
        db.execute(delete(SignInFailure).where(SignInFailure.at <= time.time() - 60))
        db.add(SignInFailure(username=username, at=time.time()))
        db.commit()


def _demo_sign_in_enabled(request: Request):
    if DEMO_SIGN_IN == "true" or (DEMO_SIGN_IN == "local" and request.client and request.client.host in _LOOPBACK):
        return
    raise HTTPException(403, "Demonstration sign-in is switched off. Configure an identity provider.")


@app.get("/api/auth/users")
def demo_users(request: Request, db: Session = Depends(get_db)):
    """Demonstration sign-in only: lists the synthetic people. This is not authentication."""
    _demo_sign_in_enabled(request)
    ws = seed.ensure_demo(db)
    return [{"id": u.id, "name": u.name, "title": u.title, "role": u.role, "supplier": u.supplier_name}
            for u in db.scalars(select(User).where(User.workspace_id == ws.id)).all()]


class Login(BaseModel):
    user_id: int


@app.post("/api/auth/login")
def login(body: Login, request: Request, db: Session = Depends(get_db)):
    _demo_sign_in_enabled(request)
    u = db.get(User, body.user_id)
    if u and not db.get(Workspace, u.workspace_id).is_demo:
        raise HTTPException(403, "Demonstration sign-in only works for the synthetic demonstration workspace")
    if not u:
        raise HTTPException(404, "Unknown user")
    token = secrets.token_urlsafe(32)
    db.add(SessionToken(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=u.id))
    return {"token": token, "user": {"id": u.id, "name": u.name, "title": u.title, "role": u.role, "supplier": u.supplier_name}}


class Account(BaseModel):
    username: str = Field(pattern=r"^[a-zA-Z0-9_.-]{3,48}$")
    password: str = Field(min_length=12, max_length=128)
    name: str = Field(default="", max_length=80)
    purpose: str = Field(default="Personal", pattern="^(Personal|Business|Procurement)$")


@app.post("/api/auth/local/{action}")
def local_account(action: str, body: Account, db: Session = Depends(get_db)):
    if action not in ("register", "login") or not _local_accounts():
        raise HTTPException(404, "Local accounts are unavailable")
    username = body.username.lower()
    if action == "login" and _failed_recently(username) >= 5:  # before the costly hash, not after it
        raise HTTPException(429, "Too many attempts. Wait a minute and try again.")
    profile = db.get(LocalProfile, username)
    salt = profile.salt if profile else secrets.token_hex(16)
    digest = _password_digest(body.password, salt)
    if action == "register":
        if not body.name.strip():
            raise HTTPException(400, "Enter your display name")
        if profile:
            raise HTTPException(409, "Choose another username or sign in")
        ws = Workspace(name=body.name.strip(), is_demo=0)
        db.add(ws)
        db.flush()
        user = User(name=body.name.strip(), title=body.purpose, role="buyer", workspace_id=ws.id)
        db.add(user)
        db.flush()
        db.add(LocalProfile(username=username, user_id=user.id, salt=salt, verifier=digest))
        try:
            db.flush()
        except IntegrityError:
            raise HTTPException(409, "Choose another username")
    else:
        if not profile or not secrets.compare_digest(digest, profile.verifier):
            _record_failure(username)
            raise HTTPException(403, "Check your username and password")
        db.execute(delete(SignInFailure).where(SignInFailure.username == username))
        user = db.get(User, profile.user_id)
    token = secrets.token_urlsafe(32)
    db.add(SessionToken(token_hash=hashlib.sha256(token.encode()).hexdigest(), user_id=user.id))
    return {"token": token, "user": {"id": user.id, "name": user.name, "title": user.title,
                                    "role": user.role, "supplier": user.supplier_name, "local": True}}


class Member(Account):
    role: str = Field(pattern="^(buyer|approver|auditor|supplier)$")
    supplier: str | None = Field(default=None, max_length=120)


def _own_workspace(db: Session, user: User) -> None:
    need(user, "buyer")
    if db.get(Workspace, user.workspace_id).is_demo:
        raise HTTPException(403, "The shared demonstration already has its own people")


@app.get("/api/team")
def team(user: User = Depends(current_user), db: Session = Depends(get_db)):
    _own_workspace(db, user)
    rows = db.execute(select(User, LocalProfile.username).join(LocalProfile, LocalProfile.user_id == User.id)
                      .where(User.workspace_id == user.workspace_id).order_by(User.id)).all()
    return [{"name": u.name, "username": username, "role": u.role, "supplier": u.supplier_name} for u, username in rows]


@app.post("/api/team")
def add_member(body: Member, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """A colleague in the same workspace, so that the person who buys need not be the person who approves."""
    _own_workspace(db, user)
    if body.role in ("approver", "auditor") and os.getenv("DP_SEPARATE_ADMIN", "").strip().lower() == "true":
        raise HTTPException(403, "An administrator adds approvers and auditors on this installation")
    username = body.username.lower()
    if db.get(LocalProfile, username):
        raise HTTPException(409, "Choose another username")
    if not body.name.strip():
        raise HTTPException(422, "Enter their display name")
    if body.role == "supplier" and not (body.supplier or "").strip():
        raise HTTPException(422, "Say which supplier this person answers for")
    member = User(name=body.name.strip(), title=body.role.capitalize(), role=body.role, workspace_id=user.workspace_id,
                  supplier_name=body.supplier.strip() if body.role == "supplier" else None)
    db.add(member)
    db.flush()
    salt = secrets.token_hex(16)
    db.add(LocalProfile(username=username, user_id=member.id, salt=salt, verifier=_password_digest(body.password, salt)))
    audit.record(db, None, user.name, "member_added", {"username": username, "role": body.role})
    return {"username": username, "role": member.role}


@app.post("/api/auth/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(db.get(SessionToken, hashlib.sha256(request.headers["authorization"][7:].strip().encode()).hexdigest()))
    return {"signed_out": True}


@app.get("/api/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "name": user.name, "title": user.title, "role": user.role, "supplier": user.supplier_name}


# ---------------- events ----------------

def event_summary(db: Session, ev: Event) -> dict:
    lv = latest_version(db, ev)
    job = db.scalars(select(AgentJob).where(AgentJob.event_id == ev.id)).first()
    return {"id": ev.id, "job_id": job.job_id if job else None, "title": ev.title, "stage": ev.stage, "is_demo": bool(ev.is_demo), "created_at": ev.created_at,
            "state": lv.state if lv else None, "state_label": lv.snapshot["decision"]["state_label"] if lv else None,
            "recommended": lv.recommended if lv else None, "award": ev.award,
            "final_state": (None if not ev.award else "award_stale" if ev.award.get("stale") else
                            "rejected" if ev.award["outcome"] == "rejected" else "approved"),
            "suppliers": len(db.scalars(select(Supplier).where(Supplier.event_id == ev.id)).all()),
            "documents": len(db.scalars(select(Document).where(Document.event_id == ev.id)).all())}


@app.get("/api/events")
def list_events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    evs = db.scalars(select(Event).where(Event.workspace_id == user.workspace_id).order_by(Event.id.desc())).all()
    return [event_summary(db, e) for e in evs]


class NewEvent(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    requirement: str = Field(min_length=20, max_length=8000)
    job_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{4,64}$")  # an agent's job, so it has one purchase


@app.post("/api/events")
def new_event(body: NewEvent, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    if not body.job_id:
        return {"id": workflow.create_event(db, user, body.title, body.requirement).id, "already_existed": False}
    key = (user.workspace_id, body.job_id)
    job = db.get(AgentJob, key)
    if job:
        return {"id": job.event_id, "already_existed": True}
    try:
        ev = workflow.create_event(db, user, body.title, body.requirement)
        db.add(AgentJob(workspace_id=key[0], job_id=key[1], event_id=ev.id))
        db.commit()
    except (IntegrityError, OperationalError):  # another request for the same job got there first
        db.rollback()
        job = db.get(AgentJob, key)
        if not job:
            raise
        return {"id": job.event_id, "already_existed": True}
    return {"id": ev.id, "already_existed": False}


@app.get("/api/events/{event_id}")
def get_event(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    lv = latest_version(db, ev)
    docs = db.scalars(select(Document).where(Document.event_id == ev.id).order_by(Document.id)).all()
    sups = db.scalars(select(Supplier).where(Supplier.event_id == ev.id).order_by(Supplier.id)).all()
    return {
        **event_summary(db, ev), "requirement": ev.requirement, "spec": ev.spec, "criteria": ev.criteria,
        "criteria_version": ev.criteria_version, "criteria_hash": ev.criteria_hash, "criteria_approved_by": ev.criteria_approved_by,
        "rfq": ev.rfq, "rfq_status": ev.rfq_status,
        "supplier_list": [{"name": s.name, "organisation": s.organisation, "eligibility": s.eligibility} for s in sups],
        "document_list": [{"id": d.id, "supplier": d.supplier, "name": d.name, "version": d.version, "status": d.status,
                           "error": d.error, "pages": d.pages, "size": d.size, "source": d.source, "warnings": d.warnings,
                           "spans": len(d.spans or []), "created_at": d.created_at} for d in docs],
        "analysis": ({"version": lv.version, "trigger": lv.trigger, "created_at": lv.created_at, "changes": lv.change_summary, **lv.snapshot}
                     if lv else None),
    }


class CriteriaBody(BaseModel):
    criteria: dict


@app.put("/api/events/{event_id}/criteria")
def put_criteria(event_id: int, body: CriteriaBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    workflow.update_criteria(db, user, event_for(db, user, event_id), body.criteria)
    return {"ok": True}


@app.post("/api/events/{event_id}/criteria/approve")
def approve_criteria(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver")
    ev = workflow.approve_criteria(db, user, event_for(db, user, event_id))
    return {"fingerprint": ev.criteria_hash, "version": ev.criteria_version}


class RfqBody(BaseModel):
    markdown: str | None = Field(default=None, max_length=50000)


@app.post("/api/events/{event_id}/rfq/approve")
def approve_rfq(event_id: int, body: RfqBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    workflow.approve_rfq(db, user, event_for(db, user, event_id), body.markdown)
    return {"ok": True}


@app.get("/api/events/{event_id}/rfq.{fmt}")
def export_rfq(event_id: int, fmt: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    if not ev.rfq:
        raise HTTPException(409, "Approve the criteria to generate the request")
    md = ev.rfq["markdown"]
    if fmt == "md":
        return Response(md, media_type="text/markdown", headers={"Content-Disposition": f'attachment; filename="RFQ-{ev.id}.md"'})
    if fmt == "docx":
        return Response(rfq_docx(md), media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="RFQ-{ev.id}.docx"'})
    raise HTTPException(404, "Unknown format")


class SupplierBody(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    organisation: str = Field(default="", max_length=160)


@app.post("/api/events/{event_id}/suppliers")
def add_supplier(event_id: int, body: SupplierBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    s = workflow.add_supplier(db, event_for(db, user, event_id), body.name, body.organisation)
    return {"name": s.name}


class Eligibility(BaseModel):
    eligibility: str
    note: str = Field(min_length=3, max_length=500)


@app.put("/api/events/{event_id}/suppliers/{supplier}/eligibility")
def eligibility(event_id: int, supplier: str, body: Eligibility, user: User = Depends(current_user),
                db: Session = Depends(get_db)):
    need(user, "buyer")
    workflow.set_eligibility(db, user, event_for(db, user, event_id), supplier, body.eligibility, body.note.strip())
    return {"ok": True}


@app.post("/api/events/{event_id}/documents")
def upload(event_id: int, supplier: str = Form(...), file: UploadFile = File(...),
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    ev = event_for(db, user, event_id)
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 10 MB")
    d = workflow.add_document(db, user, ev, supplier, file.filename or "document", data)
    return {"id": d.id, "status": d.status, "error": d.error}


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(Document, doc_id)
    if not d:
        raise HTTPException(404, "Not found")
    event_for(db, user, d.event_id)
    return {"id": d.id, "name": d.name, "supplier": d.supplier, "version": d.version, "status": d.status, "error": d.error,
            "pages": d.pages, "spans": d.spans or [], "source": d.source, "is_pdf": d.name.lower().endswith(".pdf"),
            "sha256": d.sha256, "warnings": d.warnings}


@app.get("/api/documents/{doc_id}/page/{page}")
def page_image(doc_id: int, page: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(Document, doc_id)
    if not d or not d.name.lower().endswith(".pdf"):
        raise HTTPException(404, "Not found")
    event_for(db, user, d.event_id)
    import pymupdf as fitz

    from . import storage

    ev = db.get(Event, d.event_id)
    pdf = fitz.open(stream=storage.read_document_bytes(d.path, ev.workspace_id, ev.id, d.sha256), filetype="pdf")
    if not 1 <= page <= len(pdf):
        raise HTTPException(404, "No such page")
    pix = pdf[page - 1].get_pixmap(dpi=110)
    return Response(pix.tobytes("png"), media_type="image/png")


# ---------------- analysis ----------------

@app.post("/api/events/{event_id}/analyse")
def analyse(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    dv = workflow.analyse(db, user, event_for(db, user, event_id), "Buyer ran the analysis")
    return {"version": dv.version, "state": dv.state}


@app.get("/api/events/{event_id}/terms")
def contract_terms(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    return workflow.contract_terms_view(db, event_for(db, user, event_id))


@app.post("/api/events/{event_id}/terms")
def read_contract_terms(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    return workflow.read_contract_terms(db, user, event_for(db, user, event_id))


@app.get("/api/events/{event_id}/assurance")
def assurance_pack(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    return assurance.pack(db, event_for(db, user, event_id))


class WhatIf(BaseModel):
    overrides: dict[str, str]


@app.post("/api/events/{event_id}/whatif")
def whatif(event_id: int, body: WhatIf, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    return workflow.whatif(db, event_for(db, user, event_id), body.overrides)


@app.get("/api/events/{event_id}/sensitivity")
def sensitivity(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    return workflow.sensitivity(db, event_for(db, user, event_id))


class Scenarios(BaseModel):
    scenarios: list[dict] = Field(min_length=1, max_length=6)


@app.post("/api/events/{event_id}/scenarios")
def scenarios(event_id: int, body: Scenarios, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    return workflow.compare_scenarios(db, event_for(db, user, event_id), body.scenarios)


@app.delete("/api/events/{event_id}")
def delete_event(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    workflow.delete_event(db, user, event_for(db, user, event_id))
    return {"deleted": True}


@app.get("/api/events/{event_id}/versions")
def versions(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    return [{"version": v.version, "trigger": v.trigger, "state": v.state, "state_label": v.snapshot["decision"]["state_label"],
             "recommended": v.recommended, "changes": v.change_summary, "created_at": v.created_at,
             "totals": {s: x["display"] + ("" if x["complete"] else " + unknown") for s, x in v.snapshot["suppliers"].items()},
             "explanation": v.snapshot["decision"]["explanation"]}
            for v in db.scalars(select(DecisionVersion).where(DecisionVersion.event_id == ev.id).order_by(DecisionVersion.version)).all()]


@app.get("/api/events/{event_id}/versions/{version}/replay")
def replay(event_id: int, version: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return workflow.replay(db, event_for(db, user, event_id), version)


# ---------------- clarifications ----------------

def clar_dict(c: Clarification) -> dict:
    return {"id": c.id, "supplier": c.supplier, "question": c.question, "status": c.status, "detail": c.detail,
            "approved_by": c.approved_by, "response": c.response, "created_at": c.created_at, "updated_at": c.updated_at}


@app.get("/api/events/{event_id}/clarifications")
def clarifications(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    return [clar_dict(c) for c in db.scalars(select(Clarification).where(Clarification.event_id == ev.id).order_by(Clarification.id)).all()]


class ClarAction(BaseModel):
    action: str
    text: str | None = Field(default=None, max_length=2000)


@app.post("/api/clarifications/{cid}")
def act_clarification(cid: int, body: ClarAction, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    c = db.get(Clarification, cid)
    if not c:
        raise HTTPException(404, "Not found")
    event_for(db, user, c.event_id)
    return clar_dict(workflow.decide_clarification(db, user, c, body.action, body.text))


@app.get("/api/supplier/inbox")
def inbox(user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "supplier")
    rows = db.scalars(select(Clarification).join(Event, Event.id == Clarification.event_id)
                      .where(Clarification.supplier == user.supplier_name, Event.workspace_id == user.workspace_id,
                             Clarification.status.in_(["sent", "answered"])).order_by(Clarification.id.desc())).all()
    # Suppliers see the question, never the buyer's thresholds or rival information.
    return [{"id": c.id, "event_id": c.event_id, "question": c.question, "status": c.status, "response": c.response,
             "sent_at": c.updated_at} for c in rows]


class Reply(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


@app.post("/api/supplier/clarifications/{cid}/reply")
def reply(cid: int, body: Reply, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "supplier")
    c = db.get(Clarification, cid)
    if not c or db.get(Event, c.event_id).workspace_id != user.workspace_id:
        raise HTTPException(404, "Not found")
    dv = workflow.supplier_reply(db, user, c, body.text)
    return {"received": True, "decision_version": dv.version}


# ---------------- award, report, audit ----------------

class AwardBody(BaseModel):
    action: str
    version: int
    supplier: str | None = None
    reason: str | None = Field(default=None, max_length=2000)


@app.post("/api/events/{event_id}/award")
def award(event_id: int, body: AwardBody, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = workflow.award(db, user, event_for(db, user, event_id), body.action, body.version, body.supplier, body.reason)
    return ev.award


@app.get("/api/events/{event_id}/approvals")
def approvals(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    return [{"gate": a.gate, "outcome": a.outcome, "reason": a.reason, "actor": a.actor, "role": a.role, "ref": a.ref,
             "created_at": a.created_at} for a in db.scalars(select(Approval).where(Approval.event_id == ev.id).order_by(Approval.id)).all()]


@app.get("/api/events/{event_id}/audit")
def get_audit(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    rows = db.scalars(select(AuditEntry).where(AuditEntry.event_id == ev.id).order_by(AuditEntry.seq)).all()
    return {"verification": audit.verify(db, ev.id),
            "entries": [{"seq": r.seq, "actor": r.actor, "action": r.action, "detail": r.detail, "hash": r.hash,
                         "prev_hash": r.prev_hash, "created_at": r.created_at} for r in rows]}


@app.get("/api/events/{event_id}/report")
def report(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ev = event_for(db, user, event_id)
    lv = latest_version(db, ev)
    if not lv:
        raise HTTPException(409, "No analysis yet")
    from .report import build_report

    return build_report(ev, lv, versions(event_id, user, db), approvals(event_id, user, db))


@app.get("/api/events/{event_id}/report.md")
def report_md(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from .report import to_markdown

    r = report(event_id, user, db)
    return Response(to_markdown(r), media_type="text/markdown",
                    headers={"Content-Disposition": f'attachment; filename="DecisionProof-report-{event_id}.md"'})


# ---------------- traces, reliability, settings ----------------

@app.get("/api/traces")
def traces(event_id: int | None = None, limit: int = 200, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer", "approver", "auditor")
    if event_id is not None:
        event_for(db, user, event_id)
    qy = select(TraceSpan).order_by(TraceSpan.id.desc()).limit(min(limit, 1000))
    if event_id is not None:
        qy = qy.where(TraceSpan.event_id == event_id)
    else:  # only spans of this workspace's events; spans without an event are never listed
        own = select(Event.id).where(Event.workspace_id == user.workspace_id)
        qy = qy.where(TraceSpan.event_id.in_(own))
    return [{"trace_id": t.trace_id, "span_id": t.span_id, "parent_id": t.parent_id, "name": t.name, "kind": t.kind,
             "start": t.start, "duration_ms": t.duration_ms, "status": t.status, "attributes": t.attributes,
             "export_configured": bool(t.exported_to_future_agi)} for t in db.scalars(qy).all()]


@app.get("/api/reliability/commercial")
def commercial_checks(user: User = Depends(current_user)):
    need(user, "buyer", "approver", "auditor")
    report = ROOT / "evaluations" / "results" / "commercial.json"
    if not report.is_file():
        return {"available": False}
    return {"available": True, **json.loads(report.read_text(encoding="utf-8"))}


@app.get("/api/reliability")
def reliability(user: User = Depends(current_user)):
    need(user, "buyer", "approver", "auditor")
    p = Path(os.getenv("EVAL_RESULTS", ROOT / "evaluations" / "results" / "latest.json"))
    if not p.exists():
        return {"available": False, "detail": "No evaluation has been run yet. Run `make eval`."}
    return {"available": True, **json.loads(p.read_text())}


def _storage_mode() -> str:
    from . import storage

    storage._aead()
    return storage.MODE + (" (development only: use a KMS-protected keyset in production)" if "development" in storage.MODE else "")


@app.get("/api/settings/status")
def status(user: User = Depends(current_user)):
    need(user, "buyer", "approver", "auditor")
    return {
        "future_agi_tracing": tracing.STATUS,
        "future_agi_evals": {"local_engine": True, "cloud": bool(os.getenv("FI_API_KEY"))},
        "language_model": {"provider": llm.PROVIDER, "available": llm.available(),
                           "detail": "Optional. The decision engine runs without a model."},
        "agent": {"enabled": os.getenv("DP_AGENT") == "1" and llm.PROVIDER == "anthropic" and llm.available(),
                  "detail": "Optional. It can flag, ask or hold a result, never change a figure."},
        "database": "postgresql" if os.getenv("DATABASE_URL", "").startswith("postgres") else "sqlite",
        "rates": {"version": rates.current()[0], "to_gbp": {k: str(v) for k, v in rates.current()[1].items()},
                  "label": "Demonstration rates, not live market rates"},
        "upload_limit_mb": MAX_BYTES // (1024 * 1024),
        "trace_masking": os.getenv("MASK_TRACE_VALUES", "true"),
        "sign_in": "Demonstration sign-in (choose a synthetic person). Not authentication." if DEMO_SIGN_IN != "false" else "Switched off",
        "external_messages": "Disabled. Supplier communication is a sandbox.",
        "document_encryption": {"algorithm": "Tink AEAD, AES-256-GCM, bound to workspace, event and content hash",
                                "keys": _storage_mode()},
    }


# ---------------- demonstration mode ----------------

@app.post("/api/demo/reset")
def demo_reset(user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    if not db.get(Workspace, user.workspace_id).is_demo:
        raise HTTPException(403, "Use the separate demo workspace")
    ev = seed.reset_demo(db, user)
    return {"event_id": ev.id}


@app.post("/api/demo/{event_id}/load-responses")
def demo_load(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    need(user, "buyer")
    ev = event_for(db, user, event_id)
    if not ev.is_demo:
        raise HTTPException(409, "Only the demonstration event can load synthetic responses")
    docs = seed.load_demo_responses(db, user, ev)
    dv = workflow.analyse(db, user, ev, "Supplier responses received")
    return {"documents": [{"name": d.name, "status": d.status} for d in docs], "version": dv.version, "state": dv.state}


class SimReply(BaseModel):
    supplier: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=5000)


@app.post("/api/demo/{event_id}/simulate-reply")
def demo_simulate_reply(event_id: int, body: SimReply, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Demonstration only: answer the open clarification as the supplier's sandbox account would.

    Labelled as simulated everywhere it appears. It goes through exactly the same reply path as a supplier.
    """
    need(user, "buyer")
    ev = event_for(db, user, event_id)
    if not ev.is_demo:
        raise HTTPException(409, "Simulated replies are only available in the demonstration event")
    c = db.scalars(select(Clarification).where(Clarification.event_id == ev.id, Clarification.supplier == body.supplier,
                                               Clarification.status == "sent")).first()
    if not c:
        raise HTTPException(409, "Approve a question to this supplier first")
    sup_user = db.scalars(select(User).where(User.workspace_id == ev.workspace_id, User.role == "supplier",
                                             User.supplier_name == body.supplier)).first()
    if not sup_user:
        raise HTTPException(404, "No sandbox account for this supplier")
    audit.record(db, ev.id, user.name, "simulated_supplier_reply", {"supplier": body.supplier, "note": "Demonstration sandbox"})
    dv = workflow.supplier_reply(db, sup_user, c, body.text)
    return {"received": True, "simulated": True, "decision_version": dv.version}


@app.get("/api/health")
def health():
    return {"ok": True}
