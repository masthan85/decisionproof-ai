"""A price the totals do not account for, or cannot be read reliably, must hold the decision."""
from decimal import Decimal

import pytest

from conftest import run, text_doc
from financial_engine.money import find_money, unreadable_amounts

QUOTE = ("Licence is £{} per year. Implementation is £20,000 one-off. Support is £5,000 per year. "
         "Data migration is £5,000 one-off. Hosting is £5,000 per year.")
A, B = QUOTE.format("30,000"), QUOTE.format("40,000")  # £145,000 and £175,000 over 36 months


def analyse(a_text, b_text=B):
    return run([text_doc("Supplier A", a_text), text_doc("Supplier B", b_text)], ["Supplier A", "Supplier B"],
               firm_only=True, approved_hash="x", current_hash="x")


@pytest.mark.parametrize("sentence", [
    "An additional platform access charge of £60,000 also applies.",
    "A further £60,000 is payable on signature.",
    "A fee of £60,000 applies after any discount.",
    "An additional platform access charge of £20,000 also applies.",  # same figure as a counted cost
])
def test_a_price_outside_the_total_holds_the_winner(sentence):
    result = analyse(f"{A} {sentence}")
    assert result.decision.recommended is None
    assert any(f.code == "unused_figure" and f.severity == "critical" for f in result.findings)


def test_a_rivals_unused_price_also_holds_the_decision():
    assert analyse(A, f"{B} Our best and final price is £100,000.").decision.recommended is None


@pytest.mark.parametrize("sentence", [
    "The total over three years is £145,000.",
    "Our liability is capped at £1,000,000.",
    "Optional training is £3,000 one-off.",
    "Licence over the three years comes to £90,000.",
    "Discount of £2,000 if signed by 31 December.",
])
def test_accounted_or_non_price_figures_do_not_hold(sentence):
    result = analyse(f"{A}\n{sentence}")
    assert result.decision.recommended == "Supplier A"


@pytest.mark.parametrize("sentence", ["A discount of £2,000 applies.", "Discount: £2,000.", "We offer a £2,000 loyalty discount."])
def test_a_stated_discount_is_still_subtracted(sentence):
    assert analyse(f"{A}\n{sentence}").costs["Supplier A"].known_total == Decimal("143000")


@pytest.mark.parametrize("amount", ["€30.000", "€ 30.000,00", "€30 000", "£30'000", "30.000 EUR", "30.000,00 €", "£30,00"])
def test_ambiguous_number_formats_are_not_read(amount):
    assert find_money(f"Licence is {amount} per year.") == []
    assert unreadable_amounts(f"Licence is {amount} per year.")


@pytest.mark.parametrize("text,value", [
    ("£1,250.50", "1250.50"), ("₹1,00,000", "100000"), ("50,000 GBP", "50000"), ("£1.5m", "1500000"),
    ("It costs £5,000.", "5000"), ("£5,000, 3 users", "5000"), ("In 2026 €5,000 is due.", "5000"),
])
def test_normal_number_formats_still_read(text, value):
    assert [m.amount for m in find_money(text)] == [Decimal(value)]
    assert unreadable_amounts(text) == []


@pytest.mark.parametrize("a_text", [
    A.replace("£30,000", "€30.000"),
    f"{A} An additional platform access charge of €60.000 also applies.",
])
def test_an_unreadable_amount_holds_the_decision(a_text):
    result = analyse(a_text)
    assert result.decision.recommended is None
    assert any(f.code == "unreadable_amount" for f in result.findings)
    assert result.costs["Supplier A"].known_total != Decimal("55076.50")


def test_award_cannot_be_approved_with_an_unused_price(client, h):
    buyer = h["buyer"]
    ev = client.post("/api/events", headers=buyer, json={
        "title": "Unused price", "requirement": "We need a data platform with support for three years."}).json()["id"]
    for name, text in (("Supplier A", f"{A} An additional platform access charge of £60,000 also applies."), ("Supplier B", B)):
        client.post(f"/api/events/{ev}/suppliers", headers=buyer, json={"name": name})
        client.post(f"/api/events/{ev}/documents", headers=buyer, data={"supplier": name},
                    files={"file": (f"{name}.txt", text.encode())})
    client.post(f"/api/events/{ev}/criteria/approve", headers=buyer)
    version = client.post(f"/api/events/{ev}/analyse", headers=buyer).json()["version"]
    reply = client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"action": "approve", "version": version})
    assert reply.status_code == 409
