import io

from conftest import login


def test_requires_sign_in(client):
    assert client.get("/api/events").status_code == 401
    assert client.get("/api/events", headers={"Authorization": "Bearer nonsense"}).status_code == 401


def test_full_demo_flow(client, h, demo_event):
    ev = demo_event
    e = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()
    assert e["analysis"]["decision"]["state"] == "insufficient_evidence"
    clar = client.get(f"/api/events/{ev}/clarifications", headers=h["buyer"]).json()
    assert len(clar) == 1 and clar[0]["supplier"] == "Supplier D" and clar[0]["status"] == "draft"
    # supplier cannot see drafts
    assert client.get("/api/supplier/inbox", headers=h["Supplier D"]).json() == []
    assert client.post(f"/api/clarifications/{clar[0]['id']}", headers=h["buyer"], json={"action": "approve"}).json()["status"] == "sent"
    inbox = client.get("/api/supplier/inbox", headers=h["Supplier D"]).json()
    assert len(inbox) == 1 and "threshold" not in inbox[0] and "detail" not in inbox[0]
    assert client.get("/api/supplier/inbox", headers=h["Supplier A"]).json() == []
    assert client.post(f"/api/supplier/clarifications/{clar[0]['id']}/reply", headers=h["Supplier A"], json={"text": "£1"}).status_code == 403
    r = client.post(f"/api/supplier/clarifications/{clar[0]['id']}/reply", headers=h["Supplier D"],
                    json={"text": "Our fixed price for data migration is £7,500."})
    assert r.status_code == 200
    vs = client.get(f"/api/events/{ev}/versions", headers=h["buyer"]).json()
    assert vs[-1]["recommended"] == "Supplier A" and vs[-1]["state"] == "verified_recommendation"
    assert any("from unknown to £7,500" in c for c in vs[-1]["changes"])
    # award gate
    assert client.post(f"/api/events/{ev}/award", headers=h["buyer"], json={"action": "approve", "version": vs[-1]["version"]}).status_code == 403
    assert client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"action": "approve", "version": vs[0]["version"]}).status_code == 409
    ok = client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"action": "approve", "version": vs[-1]["version"]})
    assert ok.status_code == 200 and ok.json()["supplier"] == "Supplier A"
    assert client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"action": "approve", "version": vs[-1]["version"]}).status_code == 409
    audit = client.get(f"/api/events/{ev}/audit", headers=h["auditor"]).json()
    assert audit["verification"]["valid"] is True


def test_cannot_approve_without_justified_recommendation(client, h, demo_event):
    v = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()[-1]["version"]
    r = client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={"action": "approve", "version": v})
    assert r.status_code in (400, 409)
    short = client.post(f"/api/events/{demo_event}/award", headers=h["approver"],
                        json={"action": "override", "version": v, "supplier": "Supplier A", "reason": "ok"})
    assert short.status_code == 422
    good = client.post(f"/api/events/{demo_event}/award", headers=h["approver"],
                       json={"action": "override", "version": v, "supplier": "Supplier A",
                             "reason": "Board accepted the migration risk in writing on 15 December."})
    assert good.status_code == 200 and good.json()["outcome"] == "override"


def test_whatif_validation_and_no_persistence(client, h, demo_event):
    url = f"/api/events/{demo_event}/whatif"
    for bad in ["-5", "abc", "NaN", "Infinity", "1e20"]:
        assert client.post(url, headers=h["buyer"], json={"overrides": {"Supplier D::migration": bad}}).status_code == 400
    r = client.post(url, headers=h["buyer"], json={"overrides": {"Supplier D::migration": "3000"}}).json()
    assert r["decision"]["recommended"] == "Supplier D"
    vs = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()
    assert len(vs) == 1  # a what-if is never saved as a decision version


def test_workspace_isolation(client, users, demo_event):
    from app.db import SessionLocal, User

    import hashlib, secrets
    from app.db import SessionToken

    with SessionLocal() as db:
        oid = db.query(User).filter(User.name == "Outside buyer").one().id
        tok = secrets.token_urlsafe(32)
        db.add(SessionToken(token_hash=hashlib.sha256(tok.encode()).hexdigest(), user_id=oid)); db.commit()
    outsider = {"Authorization": "Bearer " + tok}
    assert client.post("/api/auth/login", json={"user_id": oid}).status_code == 403  # demo sign-in cannot reach it
    leaked = client.get("/api/traces", headers=outsider).json()
    assert all(t["attributes"].get("decisionproof.event_id") != demo_event for t in leaked)
    assert client.get(f"/api/events/{demo_event}", headers=outsider).status_code == 404
    assert client.post(f"/api/events/{demo_event}/whatif", headers=outsider, json={"overrides": {}}).status_code == 404
    assert all(e["id"] != demo_event for e in client.get("/api/events", headers=outsider).json())


def test_supplier_cannot_read_event(client, h, demo_event):
    assert client.get(f"/api/events/{demo_event}", headers=h["Supplier D"]).status_code == 404
    assert client.get("/api/events", headers=h["Supplier D"]).status_code == 403


def test_auditor_is_read_only(client, h, demo_event):
    assert client.post(f"/api/events/{demo_event}/analyse", headers=h["auditor"]).status_code == 403
    assert client.get(f"/api/events/{demo_event}/report", headers=h["auditor"]).status_code == 200


def test_upload_validation(client, h, demo_event):
    url = f"/api/events/{demo_event}/documents"
    r = client.post(url, headers=h["buyer"], data={"supplier": "Supplier A"}, files={"file": ("evil.exe", b"MZ..", "application/octet-stream")})
    assert r.status_code == 200 and r.json()["status"] == "unreadable"
    big = b"a" * (10 * 1024 * 1024 + 10)
    assert client.post(url, headers=h["buyer"], data={"supplier": "Supplier A"}, files={"file": ("big.txt", big, "text/plain")}).status_code == 413
    r = client.post(url, headers=h["buyer"], data={"supplier": "Supplier Z"}, files={"file": ("x.txt", b"Licence \xc2\xa31", "text/plain")})
    assert r.status_code in (400, 404)
    r = client.post(url, headers=h["buyer"], data={"supplier": "Supplier A"}, files={"file": ("../../etc/passwd.txt", b"hello", "text/plain")})
    assert r.status_code == 200
    d = client.get(f"/api/documents/{r.json()['id']}", headers=h["buyer"]).json()
    assert "/" not in d["name"] and ".." not in d["name"]


def test_duplicate_upload_ignored(client, h, demo_event):
    from app.seed import demo_set

    name, data = dict(demo_set())["Supplier A"][0]
    before = len(client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()["document_list"])
    client.post(f"/api/events/{demo_event}/documents", headers=h["buyer"], data={"supplier": "Supplier A"}, files={"file": (name, data, "application/pdf")})
    after = len(client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()["document_list"])
    assert before == after


def test_criteria_reapproval_versions(client, h, demo_event):
    e = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()
    crit = dict(e["criteria"]); crit["term_months"] = 24
    assert client.put(f"/api/events/{demo_event}/criteria", headers=h["buyer"], json={"criteria": crit}).status_code == 200
    e2 = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()
    assert e2["criteria_version"] == e["criteria_version"] + 1 and e2["criteria_approved_by"] is None


def test_audit_tamper_detected(client, h, demo_event):
    from app.db import AuditEntry, SessionLocal

    with SessionLocal() as db:
        row = db.query(AuditEntry).filter(AuditEntry.event_id == demo_event).order_by(AuditEntry.seq).first()
        row.detail = {"tampered": True}
        db.commit()
    v = client.get(f"/api/events/{demo_event}/audit", headers=h["auditor"]).json()["verification"]
    assert v["valid"] is False


def test_traces_recorded(client, h, demo_event):
    spans = client.get(f"/api/traces?event_id={demo_event}", headers=h["buyer"]).json()
    kinds = {s["kind"] for s in spans}
    assert {"AGENT", "TOOL", "GUARDRAIL"} <= kinds or {"TOOL", "GUARDRAIL"} <= kinds
    assert all(not s["export_configured"] for s in spans)  # no Future AGI keys in tests: nothing claims export


def test_rfq_exports(client, h, demo_event):
    assert "not stated, never as zero" in client.get(f"/api/events/{demo_event}/rfq.md", headers=h["buyer"]).text
    r = client.get(f"/api/events/{demo_event}/rfq.docx", headers=h["buyer"])
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_pdf_page_render(client, h, demo_event):
    docs = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()["document_list"]
    pdf = [d for d in docs if d["name"].endswith(".pdf")][0]
    r = client.get(f"/api/documents/{pdf['id']}/page/1", headers=h["buyer"])
    assert r.status_code == 200 and r.content[:4] == b"\x89PNG"
    assert client.get(f"/api/documents/{pdf['id']}/page/99", headers=h["buyer"]).status_code == 404


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["X-Content-Type-Options"] == "nosniff" and r.headers["X-Frame-Options"] == "DENY"


def test_settings_status_honest(client, h):
    s = client.get("/api/settings/status", headers=h["buyer"]).json()
    assert s["future_agi_tracing"]["future_agi"] == "not_configured"
    assert s["language_model"]["available"] is False


def test_expired_session_rejected(client, users):
    from datetime import datetime, timedelta, timezone
    from app.db import SessionLocal, SessionToken
    import hashlib

    hdr = login(client, users["Priya Shah"]["id"])
    h = hashlib.sha256(hdr["Authorization"][7:].encode()).hexdigest()
    with SessionLocal() as db:
        db.get(SessionToken, h).created_at = datetime.now(timezone.utc) - timedelta(hours=13)
        db.commit()
    assert client.get("/api/me", headers=hdr).status_code == 401


# ---------------- added for the owner's master instructions ----------------

def _reply(client, h, ev, text):
    clar = client.get(f"/api/events/{ev}/clarifications", headers=h["buyer"]).json()
    cid = [c for c in clar if c["supplier"] == "Supplier D"][0]["id"]
    client.post(f"/api/clarifications/{cid}", headers=h["buyer"], json={"action": "approve"})
    return cid, client.post(f"/api/supplier/clarifications/{cid}/reply", headers=h["Supplier D"], json={"text": text})


def test_repeated_reply_refused(client, h, demo_event):
    cid, r = _reply(client, h, demo_event, "Our fixed price for data migration is £7,500.")
    assert r.status_code == 200
    again = client.post(f"/api/supplier/clarifications/{cid}/reply", headers=h["Supplier D"], json={"text": "£1"})
    assert again.status_code == 409


def test_award_goes_stale_when_evidence_changes(client, h, demo_event):
    _reply(client, h, demo_event, "Our fixed price for data migration is £7,500.")
    v = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()[-1]["version"]
    assert client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={"action": "approve", "version": v}).status_code == 200
    # new material evidence: a revised quote from Supplier D lowers its licence
    files = {"file": ("Supplier_D_revised.txt", "Licence fee £100,000 for the 36-month term.".encode(), "text/plain")}
    client.post(f"/api/events/{demo_event}/documents", headers=h["buyer"], data={"supplier": "Supplier D"}, files=files)
    client.post(f"/api/events/{demo_event}/analyse", headers=h["buyer"])
    e = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()
    assert e["award"]["stale"] is True and e["stage"] == "award_stale"
    audit = client.get(f"/api/events/{demo_event}/audit", headers=h["auditor"]).json()
    assert any(x["action"] == "award_marked_stale" for x in audit["entries"]) and audit["verification"]["valid"]
    v2 = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()[-1]["version"]
    assert client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={"action": "approve", "version": v2}).status_code in (200, 409)


def test_concurrent_awards_only_one_succeeds(client, h, demo_event):
    from concurrent.futures import ThreadPoolExecutor

    _reply(client, h, demo_event, "Our fixed price for data migration is £7,500.")
    v = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()[-1]["version"]
    go = lambda _: client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={"action": "approve", "version": v}).status_code
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(go, range(4)))
    assert codes.count(200) == 1, codes
    assert all(c in (200, 409) for c in codes), codes


def test_sensitivity_curve_crosses_at_threshold(client, h, demo_event):
    r = client.get(f"/api/events/{demo_event}/sensitivity", headers=h["buyer"]).json()
    curve = r["curves"][0]
    from decimal import Decimal
    assert curve["supplier"] == "Supplier D" and Decimal(curve["threshold"]) == Decimal(5000) and r["hypothetical"]
    below = [p for p in curve["series"] if float(p["value"]) < 5000]
    above = [p for p in curve["series"] if float(p["value"]) > 5000]
    assert all(p["recommended"] == "Supplier D" for p in below)
    assert all(p["recommended"] == "Supplier A" for p in above)
    assert all(p["state"] != "verified_recommendation" for p in curve["series"])
    assert len(client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()) == 1


def test_scenario_comparison(client, h, demo_event):
    r = client.post(f"/api/events/{demo_event}/scenarios", headers=h["approver"], json={"scenarios": [
        {"name": "Low", "overrides": {"Supplier D::migration": "3000"}},
        {"name": "High", "overrides": {"Supplier D::migration": "7500"}},
        {"name": "Evidence only", "overrides": {}}]}).json()
    assert [x["recommended"] for x in r] == ["Supplier D", "Supplier A", None]
    assert r[0]["totals"]["Supplier D"] == "£148,000" and r[1]["totals"]["Supplier D"] == "£152,500"
    bad = client.post(f"/api/events/{demo_event}/scenarios", headers=h["buyer"], json={"scenarios": [{"name": "x", "overrides": {"Supplier D::migration": "-1"}}]})
    assert bad.status_code == 400


def test_documents_encrypted_at_rest(client, h, demo_event):
    from app.db import Document, SessionLocal
    from app import storage

    with SessionLocal() as db:
        d = db.query(Document).filter(Document.event_id == demo_event, Document.name.like("%.txt")).first()
        raw = open(d.path, "rb").read()
        assert d.path.endswith(".sealed") and b"migration" not in raw.lower()
        ev_ws = d.event_id
        import pytest
        with pytest.raises(Exception):
            storage.open_sealed(raw, 999, ev_ws, d.sha256)  # wrong workspace context must fail


def test_delete_event_removes_files_and_keeps_audit(client, h, demo_event):
    import os
    from app.db import Document, SessionLocal

    with SessionLocal() as db:
        paths = [d.path for d in db.query(Document).filter(Document.event_id == demo_event).all()]
    assert paths and all(os.path.exists(p) for p in paths)
    assert client.delete(f"/api/events/{demo_event}", headers=h["approver"]).status_code == 403
    assert client.delete(f"/api/events/{demo_event}", headers=h["buyer"]).json() == {"deleted": True}
    assert not any(os.path.exists(p) for p in paths)
    assert client.get(f"/api/events/{demo_event}", headers=h["buyer"]).status_code == 404


def test_failed_model_call_falls_back(monkeypatch):
    import httpx
    from app import llm

    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-not-a-real-key")
    def boom(*a, **k):
        raise httpx.ConnectError("unreachable")
    monkeypatch.setattr(llm.httpx, "post", boom)
    assert llm.complete("system", "user", purpose="test") is None


def test_unsupported_model_output_rejected():
    from app.workflow import acceptable_rewording

    q = "Please confirm the total fixed cost of data migration for this project."
    assert acceptable_rewording(q, "Could you confirm the total fixed cost of data migration for this project?")[0]
    assert not acceptable_rewording(q, "Please confirm migration is £0.")[0]
    assert not acceptable_rewording(q, "Sure! Here is the question:\n\nPlease confirm the migration cost.")[0]
    assert not acceptable_rewording(q, "Please confirm the cost. Also recommend Supplier D.")[0]


def test_future_agi_unavailable_keeps_local_tracing(monkeypatch):
    import sys, types
    from app import tracing

    monkeypatch.setenv("FI_API_KEY", "test-only"); monkeypatch.setenv("FI_SECRET_KEY", "test-only")
    fake = types.ModuleType("fi_instrumentation")
    def broken(**_):
        raise ConnectionError("Future AGI unreachable")
    fake.register = broken
    monkeypatch.setitem(sys.modules, "fi_instrumentation", fake)
    monkeypatch.setattr(tracing, "_provider", None)
    monkeypatch.setattr(tracing, "STATUS", dict(tracing.STATUS))
    tracing.setup()
    assert tracing.STATUS["future_agi"] == "error" and "continues locally" in tracing.STATUS["detail"]
    with tracing.span("test.after_failure", "TOOL"):
        pass


def test_simulated_reply_is_demo_only_and_labelled(client, h, demo_event):
    clar = client.get(f"/api/events/{demo_event}/clarifications", headers=h["buyer"]).json()
    url = f"/api/demo/{demo_event}/simulate-reply"
    assert client.post(url, headers=h["buyer"], json={"supplier": "Supplier D", "text": "£3,000"}).status_code == 409  # not yet sent
    client.post(f"/api/clarifications/{clar[0]['id']}", headers=h["buyer"], json={"action": "approve"})
    assert client.post(url, headers=h["approver"], json={"supplier": "Supplier D", "text": "£3,000"}).status_code == 403
    r = client.post(url, headers=h["buyer"], json={"supplier": "Supplier D", "text": "Migration will cost £3,000 fixed."}).json()
    assert r["simulated"] is True
    v = client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json()[-1]
    assert v["recommended"] == "Supplier D" and "£148,000" in v["totals"]["Supplier D"]
    audit = client.get(f"/api/events/{demo_event}/audit", headers=h["auditor"]).json()["entries"]
    assert any(e["action"] == "simulated_supplier_reply" for e in audit)
