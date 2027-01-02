"""Job identity and the five limitations recorded before a pilot (R-05, R-07, R-08, R-09, R-11, R-12)."""
import json
import secrets
import threading

import pytest

from app import api, audit
from app.db import SessionLocal
from financial_engine.money import DEMO_RATES_TO_GBP

from test_assurance import get, new_event, status

REQ = "We need a data platform with support for three years."


def create(client, h, job_id, title="Agent purchase"):
    return client.post("/api/events", headers=h["buyer"], json={"title": title, "requirement": REQ, "job_id": job_id})


def test_one_job_has_one_purchase_however_many_times_it_asks(client, h):
    job = secrets.token_hex(4)
    first = create(client, h, job)
    again = create(client, h, job, "Another title")
    assert first.json()["id"] == again.json()["id"] and again.json()["already_existed"] is True
    assert client.get(f"/api/events/{first.json()['id']}", headers=h["buyer"]).json()["job_id"] == job


def test_the_same_job_asking_at_once_still_gets_one_purchase(client, h):
    job, ids, gate = secrets.token_hex(4), [], threading.Barrier(6)

    def ask():
        gate.wait()
        r = create(client, h, job)
        ids.append((r.status_code, r.json().get("id")))

    threads = [threading.Thread(target=ask) for _ in range(6)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert {s for s, _ in ids} == {200} and len({i for _, i in ids}) == 1, ids


def test_writing_the_audit_log_at_once_keeps_one_chain(client, h):
    ev = create(client, h, secrets.token_hex(4)).json()["id"]
    errors, gate = [], threading.Barrier(8)

    def write(n):
        gate.wait()
        try:
            with SessionLocal() as db:
                audit.record(db, ev, "test", "concurrent", {"n": n})
                db.commit()
        except Exception as exc:
            errors.append(type(exc).__name__)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(8)]
    [t.start() for t in threads], [t.join() for t in threads]
    with SessionLocal() as db:
        assert errors == [] and audit.verify(db, ev)["valid"]


def account(**extra):
    return dict(username="u_" + secrets.token_hex(5), password=secrets.token_urlsafe(20), name="Person", **extra)


def owner(client):
    body = account()
    token = client.post("/api/auth/local/register", json=body).json()["token"]
    return {"Authorization": "Bearer " + token}, body


def test_a_buyer_cannot_make_approvers_when_administration_is_separate(client, monkeypatch):
    buyer, body = owner(client)
    monkeypatch.setenv("DP_SEPARATE_ADMIN", "true")
    refused = client.post("/api/team", headers=buyer, json=account(role="approver"))
    assert refused.status_code == 403 and "administrator" in refused.text
    assert client.post("/api/team", headers=buyer, json=account(role="supplier", supplier="Acme")).status_code == 200

    from app.admin import add_member
    person = account()
    add_member(body["username"], person["username"], "Finance", "approver", person["password"])
    who = client.post("/api/auth/local/login", json=person).json()["user"]
    assert who["role"] == "approver"


def test_local_accounts_can_stay_when_demo_sign_in_is_off(client, monkeypatch):
    monkeypatch.setattr(api, "DEMO_SIGN_IN", "false")
    assert client.post("/api/auth/local/register", json=account()).status_code == 404
    monkeypatch.setenv("LOCAL_ACCOUNTS", "true")
    assert client.post("/api/auth/local/register", json=account()).status_code == 200
    assert client.get("/api/auth/users").status_code == 403
    monkeypatch.setattr(api, "DEMO_SIGN_IN", "true")
    monkeypatch.setenv("LOCAL_ACCOUNTS", "false")
    assert client.post("/api/auth/local/register", json=account()).status_code == 404


def test_throttled_sign_ins_are_not_hashed_and_are_counted_in_the_database(client, monkeypatch):
    _, body = owner(client)
    wrong = {**body, "password": "not-the-password-at-all"}
    assert [client.post("/api/auth/local/login", json=wrong).status_code for _ in range(5)] == [403] * 5
    from app.db import SignInFailure
    with SessionLocal() as db:
        assert db.query(SignInFailure).filter(SignInFailure.username == body["username"].lower()).count() == 5
    monkeypatch.setattr(api, "_password_digest", lambda *a: pytest.fail("hashed a throttled attempt"))
    assert client.post("/api/auth/local/login", json=body).status_code == 429


def rates_file(path, usd, version):
    path.write_text(json.dumps({"version": version, "approved_by": "Finance", "as_of": "2027-01-02",
                                "rates_to_gbp": {**{k: str(v) for k, v in DEMO_RATES_TO_GBP.items()}, "USD": usd}}))


def test_approved_rates_are_recorded_replayed_and_make_old_analyses_stale(client, h, tmp_path, monkeypatch):
    file = tmp_path / "rates.json"
    rates_file(file, "0.50", "fx-1")
    monkeypatch.setenv("FX_RATES_FILE", str(file))
    ev = new_event(client, h, Supplier_A="Licence is $1,000 per year. Implementation, support, data migration and hosting are included.")
    client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"])
    version = client.post(f"/api/events/{ev}/analyse", headers=h["buyer"]).json()["version"]
    analysis = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]
    assert analysis["rates_version"] == "fx-1" and analysis["suppliers"]["Supplier A"]["known_total"] == "1500.00"

    rates_file(file, "0.60", "fx-2")
    assert status(get(client, h, ev))["current"] == "attention"
    replayed = client.get(f"/api/events/{ev}/versions/{version}/replay", headers=h["buyer"]).json()
    assert replayed["reproduced"], replayed["differences"]
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    after = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]
    assert after["suppliers"]["Supplier A"]["known_total"] == "1800.00"


def test_a_broken_rates_file_is_refused_not_ignored(tmp_path, monkeypatch):
    from app import rates
    file = tmp_path / "rates.json"
    file.write_text('{"version": "x", "rates_to_gbp": {"GBP": "1", "USD": "0"}}')
    monkeypatch.setenv("FX_RATES_FILE", str(file))
    with pytest.raises(ValueError):
        rates.current()
