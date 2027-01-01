"""Cases where the evidence is not enough for a verified recommendation."""
from decimal import Decimal

import pytest
from conftest import text_doc

from app.orchestrator import DocInput, run

A, B = "Supplier A", "Supplier B"
NAMES = [A, B]
WEIGHTS = {"cost": 50, "technical_compliance": 50}


def quote(supplier, text, **kw):
    return text_doc(supplier, text, **kw)


def analyse(docs, **kw):
    kw.setdefault("required", ["licence"])
    return run(docs, NAMES, firm_only=True, **kw)


def pair(first="£100,000", second="£110,000"):
    return [quote(A, f"Licence fee {first}."), quote(B, f"Licence fee {second}.")]


def scored(a, b):
    return {s: {} if v is None else {"technical_compliance": Decimal(v)} for s, v in ((A, a), (B, b))}


def blocked(result, state="human_review_required"):
    assert result.decision.state == state
    assert result.decision.recommended is None


def test_conflicting_tax_bases_block_a_recommendation():
    r = analyse(pair("£100,000 excluding VAT", "£110,000 including VAT"))
    blocked(r)
    assert any(f.code == "tax_treatment_differs" and f.severity == "critical" for f in r.findings)


def test_matching_tax_bases_do_not_block():
    r = analyse(pair("£100,000 excluding VAT", "£110,000 excluding VAT"))
    assert r.decision.state == "verified_recommendation"


def test_unreadable_document_blocks_a_recommendation():
    blocked(analyse(pair() + [DocInput("x", "addendum.pdf", A, 1, None, "corrupt")]))


def test_a_readable_newer_version_replaces_an_unreadable_one():
    newer = quote(A, "Licence fee £100,000.", name="offer.txt", version=2)
    r = analyse([DocInput("x", "offer.txt", A, 1, None, "corrupt"), newer, quote(B, "Licence fee £110,000.")])
    assert r.decision.state == "verified_recommendation"


def test_weighted_tie_needs_a_person():
    blocked(analyse(pair("£100,000", "£100,000"), mode="weighted", weights=WEIGHTS, scores=scored(10, 10)))


def test_winner_with_unclear_eligibility_needs_a_person():
    blocked(analyse(pair(), eligibility={A: "unclear", B: "eligible"}))


def test_unclear_eligibility_of_a_losing_supplier_does_not_block():
    r = analyse(pair(), eligibility={A: "eligible", B: "unclear"})
    assert r.decision.recommended == A


def test_missing_score_that_could_change_the_winner_is_not_treated_as_zero():
    blocked(analyse(pair(), mode="weighted", weights=WEIGHTS, scores=scored(None, 8)), "insufficient_evidence")


def test_missing_score_that_cannot_change_the_winner_does_not_block():
    r = analyse(pair("£100,000", "£400,000"), mode="weighted", weights={"cost": 90, "technical_compliance": 10},
                scores=scored(10, None))
    assert r.decision.recommended == A


@pytest.mark.parametrize("bad", [100, -1, "NaN"])
def test_score_outside_the_scale_is_not_used(bad):
    blocked(analyse(pair(), mode="weighted", weights=WEIGHTS, scores=scored(bad, 5)))


def test_amounts_are_shown_in_the_base_currency():
    r = analyse(pair("USD 100,000", "USD 110,000"), base="USD")
    assert "$100,000" in r.decision.explanation and "£" not in r.decision.explanation
    assert [x["display"] for x in r.decision.ranking] == ["$100,000", "$110,000"]
    from app.workflow import snapshot

    assert "£" not in str(snapshot(r))


def test_api_rejects_invalid_scores(client, h):
    event = client.post("/api/events", headers=h["buyer"], json={"title": "Scores", "requirement": "Software for 10 users"}).json()
    r = client.put(f"/api/events/{event['id']}/criteria", headers=h["buyer"],
                   json={"criteria": {"mode": "weighted", "weights": WEIGHTS, "scores": {A: {"technical_compliance": 100}}}})
    assert r.status_code == 422


def test_tax_basis_stated_by_only_one_supplier_blocks():
    blocked(analyse(pair("£100,000 excluding VAT", "£110,000")))


def test_suppliers_that_both_mix_tax_bases_block():
    mixed = "Licence fee £{} excluding VAT.\nSupport £{} including VAT."
    r = analyse([quote(A, mixed.format("100,000", "10,000")), quote(B, mixed.format("105,000", "12,000"))],
                required=["licence", "support"])
    blocked(r)


def test_a_supplier_yet_to_respond_does_not_count_as_silent_on_tax():
    r = run([quote(A, "Licence fee £100,000 excluding VAT.")], NAMES + ["Supplier C"], required=["licence"], firm_only=True)
    assert all(f.severity != "critical" for f in r.findings if f.code == "tax_treatment_differs")


def migration_pair(second):
    return [quote(A, "Licence fee £100,000. Migration is included."),
            quote(B, f"Licence fee {second}. Migration is not included.")]


def test_unknown_charge_that_could_tie_the_leader_withholds_a_winner():
    r = analyse(migration_pair("£100,000"), required=["licence", "migration"])
    blocked(r, "insufficient_evidence")
    assert "Supplier B" in r.decision.next_action


def test_unknown_charge_that_cannot_tie_or_win_does_not_block():
    assert analyse(migration_pair("£101,000"), required=["licence", "migration"]).decision.recommended == A


@pytest.mark.parametrize("first, second", [
    ("£100,000 + VAT", "£110,000 VAT included"), ("£100,000 +VAT", "£110,000 VAT inclusive"),
    ("£100,000 VAT exclusive", "£110,000 VAT inclusive"), ("£100,000 ex-VAT", "£110,000 including 20% VAT"),
    ("£100,000 including VAT", "£110,000 not including VAT"), ("£100,000 VAT excluded", "£110,000 inc. VAT"),
])
def test_common_vat_wording_is_recognised(first, second):
    r = analyse(pair(first, second))
    blocked(r)
    detail = next(f.detail for f in r.findings if f.code == "tax_treatment_differs")
    assert "excluding VAT" in detail and "including VAT" in detail


def test_vat_wording_that_cannot_be_classified_blocks():
    blocked(analyse(pair("£100,000. VAT at 20% applies", "£110,000. VAT at 20% applies")))


def test_a_vat_registration_number_is_not_a_tax_statement():
    r = analyse(pair("£100,000. VAT registration number GB123456789", "£110,000"))
    assert r.decision.state == "verified_recommendation"


def three_way(b_score="6.3", migration="not included"):
    docs = [quote(A, f"Licence fee £100,000. Migration is {migration}."),
            quote(B, "Licence fee £120,000. Migration is included."),
            quote("Supplier C", "Licence fee £200,000. Migration is included.")]
    scores = {s: {"technical_compliance": Decimal(v)} for s, v in ((A, 0), (B, b_score), ("Supplier C", 10))}
    return run(docs, [A, B, "Supplier C"], required=["licence", "migration"], mode="weighted", weights=WEIGHTS,
               scores=scores, firm_only=True)


def test_a_losing_suppliers_unknown_cost_that_could_reverse_others_withholds_a_winner():
    r = three_way()
    blocked(r, "insufficient_evidence")
    assert "Supplier A" in r.decision.next_action
    assert any(x["supplier"] == A and x["ask"] for x in r.questions)


def test_an_unknown_cost_that_cannot_reverse_others_does_not_block():
    assert three_way(b_score="2").decision.recommended == "Supplier C"
