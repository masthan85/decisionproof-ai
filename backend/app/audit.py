"""Hash-chained audit log: each entry carries the hash of the one before."""
from __future__ import annotations

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import AuditEntry, now

GENESIS = "0" * 64


def _digest(prev: str, seq: int, actor: str, action: str, detail: dict, ts: str) -> str:
    body = json.dumps({"prev": prev, "seq": seq, "actor": actor, "action": action, "detail": detail, "ts": ts},
                      sort_keys=True, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def record(db: Session, event_id: int | None, actor: str, action: str, detail: dict) -> AuditEntry:
    last = db.scalars(select(AuditEntry).where(AuditEntry.event_id == event_id).order_by(AuditEntry.seq.desc()).limit(1)).first()
    seq = (last.seq + 1) if last else 1
    prev = last.hash if last else GENESIS
    ts = now()
    detail = json.loads(json.dumps(detail, default=str))
    h = _digest(prev, seq, actor, action, detail, ts.isoformat())
    e = AuditEntry(event_id=event_id, seq=seq, actor=actor, action=action, detail=detail, prev_hash=prev, hash=h, created_at=ts)
    db.add(e)
    db.flush()
    return e


def verify(db: Session, event_id: int | None) -> dict:
    entries = db.scalars(select(AuditEntry).where(AuditEntry.event_id == event_id).order_by(AuditEntry.seq)).all()
    prev = GENESIS
    for e in entries:
        ts = e.created_at.isoformat() if e.created_at.tzinfo else e.created_at.replace(tzinfo=__import__("datetime").timezone.utc).isoformat()
        if e.prev_hash != prev or _digest(prev, e.seq, e.actor, e.action, e.detail, ts) != e.hash:
            return {"valid": False, "broken_at": e.seq, "entries": len(entries)}
        prev = e.hash
    return {"valid": True, "entries": len(entries), "head": prev}
