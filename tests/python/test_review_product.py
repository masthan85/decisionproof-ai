"""Requirements are only "checked" when a person says so, and a real account can finish a purchase."""
import secrets

from test_review_platform import analysed


def data(client, h, ev):
    return client.get(f"/api/events/{ev}", headers=h["buyer"]).json()


def set_eligibility(client, h, ev, supplier, value):
    return client.put(f"/api/events/{ev}/suppliers/{supplier}/eligibility", headers=h["buyer"],
                      json={"eligibility": value, "note": "Checked against their security pack."})


def unchecked(analysis):
    return [f for f in analysis["findings"] if f["code"] == "requirements_not_checked"]


def test_results_say_requirements_are_unchecked_until_a_person_confirms(client, h):
    ev, _ = analysed(client, h)
    first = data(client, h, ev)["analysis"]
    assert unchecked(first) and "cost comparison only" in first["decision"]["headline_findings"][0].lower()
    for supplier in ("Supplier A", "Supplier B"):
        assert set_eligibility(client, h, ev, supplier, "confirmed").status_code == 200
    second = data(client, h, ev)["analysis"]
    assert second["version"] > first["version"] and not unchecked(second)


def test_an_ineligible_supplier_cannot_win(client, h):
    ev, _ = analysed(client, h)
    set_eligibility(client, h, ev, "Supplier A", "ineligible")
    assert data(client, h, ev)["analysis"]["decision"]["recommended"] != "Supplier A"


def test_changing_eligibility_makes_an_award_stale(client, h):
    ev, _ = analysed(client, h)
    for supplier in ("Supplier A", "Supplier B"):
        set_eligibility(client, h, ev, supplier, "confirmed")
    version = data(client, h, ev)["analysis"]["version"]
    assert client.post(f"/api/events/{ev}/award", headers=h["approver"],
                       json={"action": "approve", "version": version}).status_code == 200
    set_eligibility(client, h, ev, "Supplier A", "ineligible")
    assert data(client, h, ev)["award"]["stale"] is True


def test_a_new_organisation_can_complete_an_award_with_separate_accounts(client):
    def account(**extra):
        return dict(username="u_" + secrets.token_hex(5), password=secrets.token_urlsafe(20), name="Person", **extra)

    def login(body):
        reply = client.post("/api/auth/local/login", json=body).json()
        return {"Authorization": "Bearer " + reply["token"]}, reply["user"]

    owner = account()
    buyer = {"Authorization": "Bearer " + client.post("/api/auth/local/register", json=owner).json()["token"]}
    approver, supplier = account(role="approver"), account(role="supplier", supplier="Acme")
    for person in (approver, supplier):
        assert client.post("/api/team", headers=buyer, json=person).status_code == 200
    assert {m["role"] for m in client.get("/api/team", headers=buyer).json()} == {"buyer", "approver", "supplier"}

    ev = client.post("/api/events", headers=buyer, json={"title": "Own purchase",
                     "requirement": "We need a data platform with support for three years."}).json()["id"]
    client.post(f"/api/events/{ev}/suppliers", headers=buyer, json={"name": "Acme"})
    client.post(f"/api/events/{ev}/documents", headers=buyer, data={"supplier": "Acme"}, files={"file": (
        "a.txt", b"Licence is \xc2\xa330,000 per year. Implementation, support, migration and hosting are included.")})
    client.post(f"/api/events/{ev}/criteria/approve", headers=buyer)
    version = client.post(f"/api/events/{ev}/analyse", headers=buyer).json()["version"]
    as_approver, who = login({k: approver[k] for k in ("username", "password", "name")})
    assert who["role"] == "approver"
    assert login({k: supplier[k] for k in ("username", "password", "name")})[1]["supplier"] == "Acme"
    assert client.post("/api/team", headers=as_approver, json=account(role="buyer")).status_code == 403
    assert client.put(f"/api/events/{ev}/suppliers/Acme/eligibility", headers=buyer, json={
        "eligibility": "confirmed", "note": "Checked against their security pack."}).status_code == 200
    version = client.get(f"/api/events/{ev}/versions", headers=buyer).json()[-1]["version"]
    assert client.post(f"/api/events/{ev}/award", headers=as_approver, json={
        "action": "approve", "version": version}).status_code == 200


def test_the_shared_demonstration_cannot_gain_accounts(client, h):
    body = dict(username="u_" + secrets.token_hex(5), password=secrets.token_urlsafe(20), name="N", role="approver")
    assert client.post("/api/team", headers=h["buyer"], json=body).status_code == 403


def test_every_version_of_the_guided_demonstration_replays(client, h, demo_event):
    for row in client.get(f"/api/events/{demo_event}/versions", headers=h["buyer"]).json():
        replay = client.get(f"/api/events/{demo_event}/versions/{row['version']}/replay", headers=h["buyer"]).json()
        assert replay["differences"] == []
