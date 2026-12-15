"""Synthetic demonstration workspace and people. All names and organisations are fictional."""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import audit
from .db import (Approval, AuditEntry, Clarification, DecisionVersion, Document, Event, Supplier, TraceSpan, User, Workspace)
import json
import os
from pathlib import Path

DEMO_DIR = Path(os.getenv("DEMO_DIR", Path(__file__).resolve().parents[3] / "demo" / "suppliers"))


def demo_set() -> dict[str, list[tuple[str, bytes]]]:
    """The synthetic supplier documents, read from demo/suppliers exactly as an upload would be."""
    manifest = json.loads((DEMO_DIR / "manifest.json").read_text())
    return {s: [(n, (DEMO_DIR / n).read_bytes()) for n in names] for s, names in manifest.items()}

DEMO_REQUIREMENT = ("We need an enterprise data platform implementation covering ingestion, transformation, governance, "
                    "data migration, reporting, support and three years of hosting for approximately 500 users.")
DEMO_ORGS = {"Supplier A": "Northbridge Analytics Ltd", "Supplier B": "Calderbrook Systems",
             "Supplier C": "Fenwick Digital plc", "Supplier D": "Ostara Cloud Services"}
PEOPLE = [
    ("Priya Shah", "Procurement Manager", "buyer", None),
    ("Daniel Okafor", "Finance Director", "approver", None),
    ("Ruth Ellison", "Independent Auditor", "auditor", None),
    ("Supplier A bids team", "Northbridge Analytics (synthetic)", "supplier", "Supplier A"),
    ("Supplier B bids team", "Calderbrook Systems (synthetic)", "supplier", "Supplier B"),
    ("Supplier C bids team", "Fenwick Digital (synthetic)", "supplier", "Supplier C"),
    ("Supplier D bids team", "Ostara Cloud Services (synthetic)", "supplier", "Supplier D"),
]


def ensure_demo(db: Session) -> Workspace:
    ws = db.scalars(select(Workspace).where(Workspace.is_demo == 1)).first()
    if not ws:
        ws = Workspace(name="Harrowden Retail Group (synthetic demo)", is_demo=1)
        db.add(ws)
        db.flush()
        for name, title, role, sup in PEOPLE:
            db.add(User(name=name, title=title, role=role, workspace_id=ws.id, supplier_name=sup))
        # a second, isolated workspace proves tenancy boundaries in tests
        other = Workspace(name="Other organisation (isolation test)", is_demo=0)
        db.add(other)
        db.flush()
        db.add(User(name="Outside buyer", title="Buyer elsewhere", role="buyer", workspace_id=other.id))
        db.flush()
    return ws


def reset_demo(db: Session, buyer: User) -> Event:
    from .workflow import add_supplier, create_event

    ws = ensure_demo(db)
    ids = [e.id for e in db.scalars(select(Event).where(Event.workspace_id == ws.id, Event.is_demo == 1)).all()]
    for model in (Clarification, DecisionVersion, Document, Supplier, Approval):
        db.execute(delete(model).where(model.event_id.in_(ids)))
    # Audit entries are never deleted, even on reset: the history of earlier demo runs stays verifiable.
    db.execute(delete(TraceSpan).where(TraceSpan.event_id.in_(ids)))
    db.execute(delete(Event).where(Event.id.in_(ids)))
    ev = create_event(db, buyer, "Enterprise data platform, three years", DEMO_REQUIREMENT, demo=True)
    for s, org in DEMO_ORGS.items():
        add_supplier(db, ev, s, org)
    audit.record(db, ev.id, buyer.name, "demo_reset", {"note": "Synthetic demonstration workspace created."})
    return ev


def load_demo_responses(db: Session, buyer: User, ev: Event) -> list[Document]:
    from .workflow import add_document

    out = []
    for supplier, files in demo_set().items():
        for name, data in files:
            out.append(add_document(db, buyer, ev, supplier, name, data))
    return out
