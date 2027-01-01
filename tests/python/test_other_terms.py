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
