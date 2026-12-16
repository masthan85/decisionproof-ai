"""Seven synthetic sessions share a single tender in each test."""
import pytest


@pytest.mark.parametrize("answer,winner", [
    ("£3,000 per office for 3 offices", "Supplier A"),
    ("£3,000", "Supplier D"),
    ("£5,000", None),
])
def test_procurement_handoffs(client, h, demo_event, answer, winner):
    event = f"/api/events/{demo_event}"

    def latest():
        return client.get(event + "/versions", headers=h["buyer"]).json()[-1]

    def approve(role, version):
        return client.post(event + "/award", headers=h[role],
                           json={"action": "approve", "version": version})

    def round_trip(price):
        questions = client.get(event + "/clarifications", headers=h["buyer"]).json()
        draft, = [q for q in questions if q["status"] == "draft"]
        assert draft["supplier"] == "Supplier D"
        cid = draft["id"]
        route = f"/api/clarifications/{cid}"
        sent = client.post(route, headers=h["buyer"], json={"action": "approve"})
        assert sent.json()["status"] == "sent"
        reply = f"/api/supplier/clarifications/{cid}/reply"
        payload = {"text": "Migration: " + price}
        for role in ("Supplier A", "Supplier B", "Supplier C"):
            assert client.get("/api/supplier/inbox", headers=h[role]).json() == []
            assert client.post(reply, headers=h[role], json=payload).status_code == 403
        assert client.post(reply, headers=h["Supplier D"], json=payload).status_code == 200
        assert client.post(reply, headers=h["Supplier D"], json=payload).status_code == 409
        return latest()

    initial = latest()
    pending = round_trip("£3,000 per office")
    assert pending["version"] > initial["version"] and pending["recommended"] is None
    assert approve("approver", pending["version"]).status_code in (400, 409)
    final = round_trip(answer)
    assert final["version"] > pending["version"] and final["recommended"] == winner
    assert approve("approver", pending["version"]).status_code == 409
    for role in ("buyer", "auditor"):
        assert approve(role, final["version"]).status_code == 403
    award = approve("approver", final["version"])
    if winner:
        assert award.status_code == 200 and award.json()["supplier"] == winner
    else:
        assert award.status_code in (400, 409)
    audit = client.get(event + "/audit", headers=h["auditor"]).json()
    assert audit["verification"]["valid"]
    actors = [r["actor"] for r in audit["entries"] if r["action"] == "clarification_answered"]
    assert actors == ["Supplier D bids team"] * 2
