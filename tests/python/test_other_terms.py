"""A price quoted for one contract length is not a price for another."""
import pytest

from conftest import SUPPLIERS, demo_docs, run, text_doc

REST = " Implementation, support, data migration and hosting are included."


@pytest.mark.parametrize("sentence", [
    "Licence fee £140,000 for the 36-month term.", "Total contract value £140,000 over three years.",
    "Licence fee £140,000 for 3 years.",
])
@pytest.mark.parametrize("months", [12, 48])
def test_a_fixed_term_price_is_unknown_for_another_term(sentence, months):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], months, firm_only=True, approved_hash="x", current_hash="x")
    assert not a.costs["Supplier A"].complete and a.decision.recommended is None


@pytest.mark.parametrize("sentence", [
    "Licence fee £140,000 for the 36-month term.", "Total contract value £140,000 over three years.",
])
def test_it_still_counts_for_the_term_it_was_quoted_for(sentence):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 36, firm_only=True, approved_hash="x", current_hash="x")
    assert a.costs["Supplier A"].complete and a.costs["Supplier A"].known_total == 140000


@pytest.mark.parametrize("months", [12, 24, 48, 60])
def test_the_demonstration_names_no_winner_on_prices_quoted_for_three_years(months):
    a = run(demo_docs(), SUPPLIERS, months, firm_only=True, approved_hash="x", current_hash="x")
    assert a.decision.recommended is None


def test_a_yearly_rate_agreed_for_three_years_says_nothing_about_the_fourth():
    docs = [text_doc("Supplier A", "Licence is £30,000 per year for 3 years." + REST)]
    longer = run(docs, ["Supplier A"], 48, firm_only=True, approved_hash="x", current_hash="x")
    shorter = run(docs, ["Supplier A"], 24, firm_only=True, approved_hash="x", current_hash="x")
    assert not longer.costs["Supplier A"].complete
    assert shorter.costs["Supplier A"].known_total == 60000


@pytest.mark.parametrize("sentence,total", [
    ("Licence is £30,000 per year on a 12-month rolling contract.", 90000),
    ("Licence is £90,000, payable within 1 month of order.", 90000),
    ("Licence is £90,000 one-off with warranty for 1 year.", 90000),
    ("Licence is £90,000 and this quotation is valid for 3 months.", 90000),
])
def test_other_periods_in_a_sentence_are_not_the_length_the_price_was_quoted_for(sentence, total):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 36, firm_only=True, approved_hash="x", current_hash="x")
    assert a.costs["Supplier A"].complete and a.costs["Supplier A"].known_total == total


@pytest.mark.parametrize("sentence", ["A 36-month licence costs £90,000.", "Licence is £90,000 for the initial 36-month term."])
def test_a_length_that_does_describe_the_price_is_still_read(sentence):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 48, firm_only=True, approved_hash="x", current_hash="x")
    assert not a.costs["Supplier A"].complete


@pytest.mark.parametrize("sentence,total", [
    ("Licence is £30,000 per year, minimum 12-month contract.", 90000),
    ("Licence is £1,000 per month with a 12 month minimum term.", 36000),
    ("Licence is £30,000 per year with a minimum contract term of 3 years.", 90000),
    ("Licence is £30,000 per year. The minimum term is 12 months.", 90000),
])
def test_a_minimum_contract_length_is_not_a_minimum_price(sentence, total):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 36, firm_only=True, approved_hash="x", current_hash="x")
    assert a.costs["Supplier A"].complete and a.costs["Supplier A"].known_total == total
    assert a.decision.recommended == "Supplier A"


@pytest.mark.parametrize("sentence", [
    "Licence is £30,000 per year, minimum 36-month contract.",
    "Licence is £1,000 per month with a 36 month minimum term.",
])
def test_a_minimum_longer_than_the_comparison_leaves_the_cost_unknown(sentence):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 12, firm_only=True, approved_hash="x", current_hash="x")
    assert not a.costs["Supplier A"].complete and a.decision.recommended is None


@pytest.mark.parametrize("sentence", [
    "Licence is a minimum of £30,000 per year.", "Licence is £30,000 per year, minimum 50 users.",
    "Licence is £30,000 per year with a minimum 12-month fee to be agreed.",
    "Licence is from £30,000 per year, minimum 12-month contract.",
])
def test_a_minimum_price_is_still_not_firm(sentence):
    docs = [text_doc("Supplier A", sentence + REST)]
    a = run(docs, ["Supplier A"], 36, firm_only=True, approved_hash="x", current_hash="x")
    assert not a.costs["Supplier A"].complete


def test_a_minimum_stated_in_the_next_sentence_still_counts_over_a_shorter_comparison():
    docs = [text_doc("Supplier A", "Licence is £30,000 per year. The minimum term is 36 months." + REST)]
    a = run(docs, ["Supplier A"], 12, firm_only=True, approved_hash="x", current_hash="x")
    assert not a.costs["Supplier A"].complete
