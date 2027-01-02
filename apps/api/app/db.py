from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///" + os.path.join(os.path.dirname(__file__), "..", "data", "decisionproof.db"))
if DATABASE_URL.startswith("sqlite:///"):
    os.makedirs(os.path.dirname(os.path.abspath(DATABASE_URL[len("sqlite:///"):])), exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 90} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    is_demo: Mapped[int] = mapped_column(Integer, default=0)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    title: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))  # buyer | approver | auditor | supplier
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"))
    supplier_name: Mapped[str | None] = mapped_column(String(120), nullable=True)


class LocalProfile(Base):
    __tablename__ = "local_profiles"
    username: Mapped[str] = mapped_column(String(48), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True)
    salt: Mapped[str] = mapped_column(String(32))
    verifier: Mapped[str] = mapped_column(String(128))  # scrypt, 64 bytes in hex


class SessionToken(Base):
    __tablename__ = "session_tokens"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = {"sqlite_autoincrement": True}  # ids are never reused, so audit chains never mix events
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    requirement: Mapped[str] = mapped_column(Text)
    spec: Mapped[dict] = mapped_column(JSON)
    criteria: Mapped[dict] = mapped_column(JSON)
    criteria_version: Mapped[int] = mapped_column(Integer, default=1)
    criteria_hash: Mapped[str | None] = mapped_column(String(32), nullable=True)
    criteria_approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    rfq: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    rfq_status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | approved | sent
    stage: Mapped[str] = mapped_column(String(30), default="intake")
    award_version: Mapped[int | None] = mapped_column(Integer, nullable=True)  # atomic award claim
    award: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    is_demo: Mapped[int] = mapped_column(Integer, default=0)


class AgentJob(Base):
    """One agent job has one purchase. The key makes that true however many processes ask at once."""
    __tablename__ = "agent_jobs"
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), primary_key=True, autoincrement=False)
    job_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), unique=True)


class SignInFailure(Base):
    """Failed sign-ins, shared by every process that serves the application."""
    __tablename__ = "sign_in_failures"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(48), index=True)
    at: Mapped[float] = mapped_column()


class Supplier(Base):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    organisation: Mapped[str] = mapped_column(String(160), default="")
    eligibility: Mapped[str] = mapped_column(String(20), default="eligible")


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    supplier: Mapped[str] = mapped_column(String(120))
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1)
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(Integer)
    path: Mapped[str] = mapped_column(String(400))
    status: Mapped[str] = mapped_column(String(20))  # processed | unreadable
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    pages: Mapped[int] = mapped_column(Integer, default=0)
    spans: Mapped[list | None] = mapped_column(JSON, nullable=True)
    warnings: Mapped[list | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(30), default="upload")  # upload | sandbox_reply
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # e.g. categories a clarification asked about
    uploaded_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Clarification(Base):
    __tablename__ = "clarifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    supplier: Mapped[str] = mapped_column(String(120))
    key: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON)
    question: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="draft")  # draft | sent | rejected | answered | withdrawn
    approved_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    response: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_document_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class DecisionVersion(Base):
    __tablename__ = "decision_versions"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    trigger: Mapped[str] = mapped_column(String(200))
    state: Mapped[str] = mapped_column(String(40))
    recommended: Mapped[str | None] = mapped_column(String(120), nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    change_summary: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), index=True)
    gate: Mapped[str] = mapped_column(String(30))  # criteria | rfq | clarification | award
    outcome: Mapped[str] = mapped_column(String(20))  # approved | rejected | override
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(20))
    ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditEntry(Base):
    __tablename__ = "audit"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    seq: Mapped[int] = mapped_column(Integer)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[dict] = mapped_column(JSON)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class AuditHead(Base):
    """A signed note of where each audit chain ends, so entries cannot be removed from the end unnoticed."""
    __tablename__ = "audit_heads"
    chain: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)  # event id, 0 for none
    seq: Mapped[int] = mapped_column(Integer)
    mac: Mapped[str] = mapped_column(String(64))


class TermReview(Base):
    """The latest reading of contract terms for a purchase. Holds supplier quotations, so it goes with the event."""
    __tablename__ = "term_reviews"
    event_id: Mapped[int] = mapped_column(ForeignKey("events.id"), primary_key=True, autoincrement=False)
    manifest: Mapped[str] = mapped_column(String(64))  # which documents were read
    result: Mapped[dict] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class TraceSpan(Base):
    __tablename__ = "trace_spans"
    id: Mapped[int] = mapped_column(primary_key=True)
    trace_id: Mapped[str] = mapped_column(String(32), index=True)
    span_id: Mapped[str] = mapped_column(String(16))
    parent_id: Mapped[str | None] = mapped_column(String(16), nullable=True)
    event_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30))
    start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[float] = mapped_column()
    status: Mapped[str] = mapped_column(String(20))
    attributes: Mapped[dict] = mapped_column(JSON)
    exported_to_future_agi: Mapped[int] = mapped_column(Integer, default=0)


UNIQUE = [Index("uq_audit_seq", AuditEntry.event_id, AuditEntry.seq, unique=True),
          Index("uq_decision_version", DecisionVersion.event_id, DecisionVersion.version, unique=True),
          Index("uq_supplier_name", Supplier.event_id, Supplier.name, unique=True)]


def init_db():
    if not DATABASE_URL.startswith("sqlite"):
        return  # a server database is created and upgraded with `alembic upgrade head` only
    Base.metadata.create_all(engine)
    for index in UNIQUE:  # create_all adds indexes to new tables only
        try:
            index.create(engine, checkfirst=True)
        except Exception as exc:  # existing duplicate rows: keep running and say so
            logging.getLogger("decisionproof.db").warning("Could not add %s: %s", index.name, type(exc).__name__)
