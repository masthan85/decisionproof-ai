"""Hash-chained audit log: each entry carries the hash of the one before."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .db import AuditEntry, AuditHead, Event, now

GENESIS = "0" * 64


_KEY_PATH = Path(os.getenv("AUDIT_KEY_PATH", Path(__file__).resolve().parents[1] / "data" / "audit.key"))


def _key() -> bytes:
    """AUDIT_KEY from the environment, or a key file created beside the local data."""
    if os.getenv("AUDIT_KEY"):
        return os.environ["AUDIT_KEY"].encode()
    if not _KEY_PATH.exists():
        _KEY_PATH.parent.mkdir(parents=True, exist_ok=True)
        try:
            with os.fdopen(os.open(_KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
                f.write(secrets.token_hex(32))
        except FileExistsError:
            pass
    return _KEY_PATH.read_text().strip().encode()


def _mac(chain: int, seq: int, head: str) -> str:
    return hmac.new(_key(), f"{chain}|{seq}|{head}".encode(), hashlib.sha256).hexdigest()


def _digest(prev: str, seq: int, actor: str, action: str, detail: dict, ts: str) -> str:
    body = json.dumps({"prev": prev, "seq": seq, "actor": actor, "action": action, "detail": detail, "ts": ts},
                      sort_keys=True, default=str)
    return hashlib.sha256(body.encode()).hexdigest()


def record(db: Session, event_id: int | None, actor: str, action: str, detail: dict) -> AuditEntry:
    if event_id is not None:  # writers to one purchase's chain take turns: this locks its row until they commit
        db.flush()
        db.execute(update(Event).where(Event.id == event_id).values(stage=Event.stage))
    last = db.scalars(select(AuditEntry).where(AuditEntry.event_id == event_id).order_by(AuditEntry.seq.desc()).limit(1)).first()
    seq = (last.seq + 1) if last else 1
    prev = last.hash if last else GENESIS
    ts = now()
    detail = json.loads(json.dumps(detail, default=str))
    h = _digest(prev, seq, actor, action, detail, ts.isoformat())
    e = AuditEntry(event_id=event_id, seq=seq, actor=actor, action=action, detail=detail, prev_hash=prev, hash=h, created_at=ts)
    db.add(e)
    chain = event_id or 0
    mark = db.get(AuditHead, chain)
    if mark is None:
        db.add(AuditHead(chain=chain, seq=seq, mac=_mac(chain, seq, h)))
    else:
        mark.seq, mark.mac = seq, _mac(chain, seq, h)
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
    mark = db.get(AuditHead, event_id or 0)
    last = entries[-1].seq if entries else 0
    # Every purchase begins with an entry, so an empty log is a removed one, with or without its signed end.
    missing_all = not entries and (mark is not None or event_id is not None)
    if missing_all or entries and (mark is None or mark.seq != last
                                   or not hmac.compare_digest(mark.mac, _mac(event_id or 0, last, prev))):
        return {"valid": False, "broken_at": last, "entries": len(entries),
                "detail": "The signed end of this log does not match, so entries may have been removed."}
    return {"valid": True, "entries": len(entries), "head": prev}
