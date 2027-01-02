"""Defects from the review of 2 January 2027, after pull request 19 (R-02 to R-06 and R-10)."""
import pytest

from requirements_agent.intake import draft_spec

from test_assurance import A, B, get, new_event, ready

BASE = "We need a data platform. "


def nfr(spec, key):
    return next((n for n in spec["non_functional"] if n["key"] == key), None)


@pytest.mark.parametrize("sentence", ["Data residency must be in India.", "Our data must be stored in India."])
def test_residency_keeps_the_buyers_geography(sentence):
    item = nfr(draft_spec(BASE + sentence), "data_residency")
    assert item["mandatory"] and "India" in item["text"] and "UK" not in item["text"]


def test_a_buyers_exit_terms_are_not_rewritten():
    item = nfr(draft_spec(BASE + "We accept an exit fee."), "exit")
    assert "no extra cost" not in item["text"] and "accept an exit fee" in item["text"]


@pytest.mark.parametrize("sentence,absent", [
    ("No migration or training is required.", ["migration", "training"]),
    ("We do not need training.", ["training"]),
    ("Migration is not required.", ["migration"]),
    ("Training is out of scope.", ["training"]),
    ("We want it without any data migration.", ["migration"]),
    ("Support is included, training is not.", ["training"]),
])
def test_what_the_buyer_rules_out_is_not_required(sentence, absent):
    spec = draft_spec(BASE + sentence)
    assert not set(absent) & {f["key"] for f in spec["functional"]}
    assert not set(absent) & set(spec["criteria"]["required_cost_categories"])
    assert set(absent) <= set(spec["excluded"])


@pytest.mark.parametrize("sentence,key", [
    ("We need hosting with no hidden charges.", "hosting"),
    ("No training is required but migration is.", "migration"),
    ("Migration must happen with no downtime.", "migration"),
    ("There must be no migration fees, and we need the reports migrated.", "migration"),
])
def test_a_nearby_no_does_not_remove_a_requirement(sentence, key):
    assert key in {f["key"] for f in draft_spec(BASE + sentence)["functional"]}


def test_optional_is_not_mandatory():
    spec = draft_spec(BASE + "Training is optional.")
    item = next(f for f in spec["functional"] if f["key"] == "training")
    assert item["mandatory"] is False and "training" not in spec["criteria"]["required_cost_categories"]


@pytest.mark.parametrize("sentence,months", [
    ("The contract is for 3.5 years.", 42),
    ("A three-year contract with 6-month implementation.", 36),
    ("Implementation within 6 months, on a five year contract.", 60),
    ("Suppliers give 3 months notice. The term is 24 months.", 24),
    ("We want it live within 9 months.", 36),
    ("Budget is for 2 years.", 24),
    ("A 36 month agreement.", 36),
])
def test_the_contract_length_is_not_a_delivery_or_notice_time(sentence, months):
    assert draft_spec(BASE + sentence)["term_months"] == months


def test_an_unstated_length_is_asked_about():
    assert "term" in {q["key"] for q in draft_spec(BASE + "Go live within 9 months.")["questions"]}


def confirm(client, h, ev):
    for name in ("Supplier A", "Supplier B"):
        client.put(f"/api/events/{ev}/suppliers/{name}/eligibility", headers=h["buyer"],
                   json={"eligibility": "confirmed", "note": "Checked the response."})


def event(client, h, ev):
    return client.get(f"/api/events/{ev}", headers=h["buyer"]).json()


def eligibility(client, h, ev):
    return {s["name"]: s["eligibility"] for s in event(client, h, ev)["supplier_list"]}


def test_a_new_document_withdraws_that_suppliers_confirmation(client, h):
    ev = ready(client, h)
    confirm(client, h, ev)
    client.post(f"/api/events/{ev}/documents", headers=h["buyer"], data={"supplier": "Supplier A"},
                files={"file": ("more.txt", b"Hosting has moved outside the UK.", "text/plain")})
    assert eligibility(client, h, ev) == {"Supplier A": "not_checked", "Supplier B": "confirmed"}


def test_changing_mandatory_requirements_withdraws_confirmations(client, h):
    ev = ready(client, h)
    confirm(client, h, ev)
    criteria = event(client, h, ev)["criteria"]
    client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": {**criteria, "term_months": 48}})
    assert set(eligibility(client, h, ev).values()) == {"confirmed"}  # the requirements are the same
    client.put(f"/api/events/{ev}/criteria", headers=h["buyer"],
               json={"criteria": {**criteria, "mandatory": criteria["mandatory"] + ["data_residency"]}})
    assert set(eligibility(client, h, ev).values()) == {"not_checked"}


def test_reopened_criteria_put_the_request_back_to_draft(client, h):
    ev = ready(client, h)
    assert client.post(f"/api/events/{ev}/rfq/approve", headers=h["buyer"], json={}).status_code == 200
    assert event(client, h, ev)["rfq_status"] == "sent"
    criteria = event(client, h, ev)["criteria"]
    client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": {**criteria, "term_months": 48}})
    assert event(client, h, ev)["rfq_status"] == "draft"
