"""A reservation anywhere in the winner's documents must hold the result."""
import pytest

from conftest import run, text_doc
from test_unused_and_unreadable_prices import A, B, analyse


@pytest.mark.parametrize("sentence", [
    "All annual charges are indexed to CPI.",
    "This figure may change after discovery.",
    "We do not provide data migration.",
    "Prices exclude travel.",
    "This quotation expired on 1 March 2025 and is withdrawn.",
    "We cannot meet the UK data residency requirement.",
    "A further 60,000 is payable on signature.",
    "An additional hosting charge of £5,000 also applies.",
])
def test_a_reservation_holds_the_winner(sentence):
    assert analyse(f"{A}\n{sentence}").decision.recommended is None


@pytest.mark.parametrize("old,new", [
    ("£30,000 per year", "£30,000 per year for years 1 and 2"),
    ("Data migration is £5,000 one-off.", "Data migration cannot be delivered for £5,000."),
])
def test_a_reserved_price_holds_the_winner(old, new):
    assert analyse(A.replace(old, new)).decision.recommended is None


@pytest.mark.parametrize("sentence", [
    "There are no hidden charges.",
    "Our quotation is valid for 90 days.",
    "We support 500 users and hold ISO 27001 certificate number 12345.",
    "Data is stored in the UK.",
])
def test_ordinary_sentences_do_not_hold(sentence):
    assert analyse(f"{A}\n{sentence}").decision.recommended == "Supplier A"


def test_a_replacement_under_the_same_name_clears_an_old_reservation():
    docs = [text_doc("Supplier A", f"{A}\nAll annual charges are indexed to CPI.", name="a.txt", version=1),
            text_doc("Supplier A", f"{A}\nAll annual charges are fixed.", name="a.txt", version=2),
            text_doc("Supplier B", B)]
    result = run(docs, ["Supplier A", "Supplier B"], firm_only=True, approved_hash="x", current_hash="x")
    assert result.decision.recommended == "Supplier A"


@pytest.mark.parametrize("sentence", [
    "Our liability is limited to £1,000,000.",
    "We hold professional indemnity insurance of up to £5,000,000.",
    "The first year includes a named account manager.",
])
def test_statements_about_the_supplier_do_not_hold(sentence):
    assert analyse(f"{A}\n{sentence}").decision.recommended == "Supplier A"


@pytest.mark.parametrize("sentence", ["Support is included for the first year.", "The licence fee covers years 1 and 2."])
def test_a_price_for_part_of_the_term_still_holds(sentence):
    assert analyse(f"{A}\n{sentence}").decision.recommended is None


def test_a_liability_fee_is_still_a_price():
    assert analyse(f"{A}\nA liability insurance fee of £4,000 applies.").decision.recommended is None
