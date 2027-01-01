"""Ingestion limits, audit integrity, reproducibility, sign-in and schema."""
import io
import secrets
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import delete, select

from app import agent, audit
from app.db import AuditEntry, AuditHead, SessionLocal
from evidence_engine import readers
from test_review_api import new_event

QUOTE = "Licence is £30,000 per year. Implementation, support, migration and hosting are included."


def analysed(client, h):
    ev = new_event(client, h, Supplier_A=QUOTE, Supplier_B=QUOTE.replace("30,000", "40,000"))
    client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"])
    version = client.post(f"/api/events/{ev}/analyse", headers=h["buyer"]).json()["version"]
    return ev, version


def test_oversized_archives_are_refused():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("xl/worksheets/sheet1.xml", b"0" * (readers.MAX_UNPACKED_BYTES + 1))
    with pytest.raises(readers.UnreadableDocument, match="expands"):
        readers.read_document("big.xlsx", buf.getvalue())


def test_documents_with_too_many_passages_are_refused():
    with pytest.raises(readers.UnreadableDocument, match="too long"):
        readers.read_document("big.txt", b"line\n" * (readers.MAX_SPANS + 1))


def test_parsing_does_not_run_on_the_request_loop():
    import inspect

    from app import api

    assert not inspect.iscoroutinefunction(api.upload)


@pytest.mark.parametrize("removed", [1, 3])
def test_removed_audit_entries_are_detected(client, h, removed):
    ev, _ = analysed(client, h)
    assert client.get(f"/api/events/{ev}/audit", headers=h["buyer"]).json()["verification"]["valid"]
    with SessionLocal() as db:
        last = db.scalars(select(AuditEntry.seq).where(AuditEntry.event_id == ev).order_by(AuditEntry.seq.desc())).first()
        db.execute(delete(AuditEntry).where(AuditEntry.event_id == ev, AuditEntry.seq > last - removed))
        db.commit()
        assert audit.verify(db, ev)["valid"] is False


def test_a_past_decision_can_be_replayed(client, h):
    ev, version = analysed(client, h)
    criteria = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["criteria"]
    client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": {**criteria, "term_months": 12}})
    replay = client.get(f"/api/events/{ev}/versions/{version}/replay", headers=h["buyer"]).json()
    assert replay["reproduced"] is True and replay["differences"] == []
    stored = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]["inputs"]
    assert stored["criteria"]["term_months"] == 36 and stored["engine_version"] and stored["rates"]["GBP"] == "1"


def test_replay_names_a_difference(client, h, monkeypatch):
    from app import orchestrator

    ev, version = analysed(client, h)
    monkeypatch.setattr(orchestrator, "ENGINE_VERSION", "something-else")
    replay = client.get(f"/api/events/{ev}/versions/{version}/replay", headers=h["buyer"]).json()
    assert replay["reproduced"] is False and "engine" in replay["differences"][0]


def test_repeated_wrong_passwords_are_slowed(client):
    account = dict(username="u_" + secrets.token_hex(5), password=secrets.token_urlsafe(20), name="N")
    client.post("/api/auth/local/register", json=account)
    wrong = {**account, "password": "not-the-password-123"}
    codes = [client.post("/api/auth/local/login", json=wrong).status_code for _ in range(6)]
    assert codes[:5] == [403] * 5 and codes[5] == 429


def test_demo_sign_in_defaults_to_this_computer_only(client, monkeypatch):
    from app import api

    monkeypatch.setattr(api, "DEMO_SIGN_IN", "local")
    assert client.get("/api/auth/users").status_code == 403  # the test client is not a loopback address
    monkeypatch.setattr(api, "DEMO_SIGN_IN", "true")
    assert client.get("/api/auth/users").status_code == 200


def test_a_concern_may_quote_any_passage_of_that_supplier():
    from test_agent import FIRM, case

    docs, a = case(FIRM)
    line = next(l for l in a.lines if l.supplier == "Supplier D" and l.category == "migration")
    run = agent._Run(a, docs, [], 36, {})
    assert run.report_concern(line.id, "scope", "Support is included.") == "recorded"
    assert run.report_concern(line.id, "scope", "Licence: £50,000 per year.") != "recorded"  # a rival's words
    assert run.report_concern(line.id, "scope", "Support") != "recorded"  # too little to mean anything


def test_migrations_match_the_models(tmp_path):
    import subprocess
    import sys

    api = Path(__file__).resolve().parents[2] / "apps" / "api"
    env = {**__import__("os").environ, "DATABASE_URL": f"sqlite:///{tmp_path}/m.db",
           "PYTHONPATH": __import__("os").pathsep.join(sys.path)}
    for command in (["upgrade", "head"], ["check"]):
        done = subprocess.run([sys.executable, "-m", "alembic", *command], cwd=api, env=env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr[-600:]


def test_the_password_hash_fits_its_column(client):
    from app.db import LocalProfile

    account = dict(username="u_" + secrets.token_hex(5), password=secrets.token_urlsafe(20), name="N")
    assert client.post("/api/auth/local/register", json=account).status_code == 200
    with SessionLocal() as db:
        stored = db.get(LocalProfile, account["username"]).verifier
    assert len(stored) <= LocalProfile.__table__.c.verifier.type.length  # SQLite would not complain


@pytest.mark.parametrize("head_removed_too", [False, True])
def test_removing_the_whole_audit_log_is_detected(client, h, head_removed_too):
    ev, _ = analysed(client, h)
    with SessionLocal() as db:
        db.execute(delete(AuditEntry).where(AuditEntry.event_id == ev))
        if head_removed_too:
            db.execute(delete(AuditHead).where(AuditHead.chain == ev))
        db.commit()
        assert audit.verify(db, ev)["valid"] is False


def test_a_changed_audit_entry_is_detected(client, h):
    ev, _ = analysed(client, h)
    with SessionLocal() as db:
        db.scalars(select(AuditEntry).where(AuditEntry.event_id == ev)).first().actor = "someone else"
        db.commit()
        assert audit.verify(db, ev)["valid"] is False
