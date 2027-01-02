"""R-13 to R-16, from the review after pull request 20."""
import pytest

from requirements_agent.intake import draft_spec

from test_assurance import ready
from test_review_r import BASE, confirm, eligibility, event


def mandatory(spec):
    return {f["key"]: f["mandatory"] for f in spec["functional"]}


@pytest.mark.parametrize("sentence,expected", [
    ("Migration is mandatory and training is optional.", {"migration": True, "training": False}),
    ("Training is optional and migration is required.", {"migration": True, "training": False}),
    ("Optional: training. We need migration.", {"migration": True, "training": False}),
    ("Training and support are optional.", {"training": False, "support": False}),
    ("Training would be nice to have.", {"training": False}),
    ("We need support, with optional training.", {"support": True, "training": False}),
    ("We would like training as an optional extra.", {"training": False}),
])
def test_optional_applies_only_to_its_own_requirement(sentence, expected):
    got = mandatory(draft_spec(BASE + sentence))
    assert {k: got.get(k) for k in expected} == expected


def test_a_long_contract_is_not_shortened():
    spec = draft_spec(BASE + "The contract is for 15 years.")
    assert spec["term_months"] == spec["criteria"]["term_months"] == 180


def test_an_unsupported_length_is_refused_not_changed(client, h):
    r = client.post("/api/events", headers=h["buyer"], json={"title": "Too long",
                    "requirement": "We need a data platform on a 40 year contract."})
    assert r.status_code == 422 and "30 years" in r.text


def test_a_fifteen_year_purchase_can_be_approved(client, h):
    ev = client.post("/api/events", headers=h["buyer"], json={"title": "Fifteen years",
                     "requirement": "We need a data platform on a 15 year contract."}).json()["id"]
    assert client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"]).status_code == 200
    criteria = event(client, h, ev)["criteria"]
    r = client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": criteria})
    assert r.status_code == 200, r.text


@pytest.mark.parametrize("sentence,options", [
    ("Contract duration should be 18 or 36 months depending on price.", [18, 36]),
    ("We want a contract of 2 to 5 years.", [24, 60]),
    ("Either a 3 year term or a 5 year term.", [36, 60]),
])
def test_alternative_lengths_are_asked_about(sentence, options):
    spec = draft_spec(BASE + sentence)
    question = next(q["question"] for q in spec["questions"] if q["key"] == "term")
    assert spec["term_options"] == options and spec["term_months"] == options[-1]
    assert all(str(n) in question for n in options)


def test_an_extension_is_not_an_alternative_length():
    spec = draft_spec(BASE + "A 3 year contract with an option to extend by 2 years.")
    assert spec["term_months"] == 36 and spec["term_options"] == []


def test_changed_requirements_reassess_excluded_suppliers_too(client, h):
    ev = ready(client, h)
    confirm(client, h, ev)
    client.put(f"/api/events/{ev}/suppliers/Supplier B/eligibility", headers=h["buyer"],
               json={"eligibility": "ineligible", "note": "No UK hosting."})
    criteria = event(client, h, ev)["criteria"]
    client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": {**criteria, "mandatory": []}})
    assert set(eligibility(client, h, ev).values()) == {"not_checked"}


def test_a_new_document_reassesses_an_excluded_supplier(client, h):
    ev = ready(client, h)
    client.put(f"/api/events/{ev}/suppliers/Supplier B/eligibility", headers=h["buyer"],
               json={"eligibility": "ineligible", "note": "No UK hosting."})
    client.post(f"/api/events/{ev}/documents", headers=h["buyer"], data={"supplier": "Supplier B"},
                files={"file": ("fix.txt", b"We now host in the UK.", "text/plain")})
    assert eligibility(client, h, ev)["Supplier B"] == "not_checked"
