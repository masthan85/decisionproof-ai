"""Defects from the 2 January 2027 review (DP-12 and DP-13)."""
from app import explain

from test_assurance import get, ready

NOT_APPROVED = " The evaluation criteria have not been approved yet."
SEEDED = "Licence is £30,000 per year. Implementation is £12,000 one-off."


def snap(client, h, ev):
    return client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]


def test_saying_approved_criteria_are_unapproved_is_not_supported(client, h):
    s = snap(client, h, ready(client, h))
    assert s["criteria_approved"] is True and explain.problems(s) == []
    s["decision"]["explanation"] += NOT_APPROVED
    assert explain.problems(s)


def test_saying_unapproved_criteria_are_unapproved_is_supported(client, h):
    from test_assurance import A, B, new_event

    ev = new_event(client, h, Supplier_A=A, Supplier_B=B)
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    s = snap(client, h, ev)
    assert s["criteria_approved"] is False and NOT_APPROVED.strip() in s["decision"]["explanation"]
    assert explain.problems(s) == []


def award(client, h, ev, **body):
    version = snap(client, h, ev)["version"]
    return client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"version": version, **body})


def confirm(client, h, ev):
    for name in ("Supplier A", "Supplier B"):
        client.put(f"/api/events/{ev}/suppliers/{name}/eligibility", headers=h["buyer"],
                   json={"eligibility": "confirmed", "note": "Checked the response."})
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])


def test_approval_needs_every_required_check(client, h):
    ev = ready(client, h)
    assert not get(client, h, ev)["ready"]
    refused = award(client, h, ev, action="approve")
    assert refused.status_code == 409 and "Mandatory requirements recorded" in refused.text
    confirm(client, h, ev)
    assert get(client, h, ev)["ready"]
    assert award(client, h, ev, action="approve").status_code == 200


def test_an_override_records_the_checks_it_went_past(client, h):
    ev = ready(client, h)
    r = award(client, h, ev, action="override", supplier="Supplier A", reason="Chosen on support quality.")
    assert r.status_code == 200, r.text
    decided = client.get(f"/api/events/{ev}", headers=h["approver"]).json()["award"]
    assert "Mandatory requirements recorded" in decided["outstanding"]


def test_the_demonstration_says_its_requirements_check_is_synthetic(client, h, demo_event):
    log = client.get(f"/api/events/{demo_event}/audit", headers=h["auditor"]).text
    assert log.count("eligibility_recorded") == 4 and "Synthetic demonstration" in log
