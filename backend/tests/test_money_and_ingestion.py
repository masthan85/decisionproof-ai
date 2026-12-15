from decimal import Decimal

from app.ingestion.readers import UnreadableDocument, read_document
from app.money import convert, find_money, fmt

import pytest


@pytest.mark.parametrize("text,amount,cur", [
    ("£150,000", "150000", "GBP"), ("GBP 12,500.50", "12500.50", "GBP"), ("$2,000", "2000", "USD"),
    ("€3,000", "3000", "EUR"), ("₹ 1,00,000", "100000", "INR"), ("4,000 USD", "4000", "USD"), ("£12k", "12000", "GBP"),
])
def test_money_parsing(text, amount, cur):
    m = find_money(text)[0]
    assert m.amount == Decimal(amount) and m.currency == cur


def test_conversion_is_decimal_and_versioned():
    assert convert(Decimal("1000"), "USD", "GBP") == Decimal("790.00")
    assert fmt(Decimal("152500")) == "£152,500"
    assert fmt(None) == "Not stated"


def test_rejects_disguised_file():
    with pytest.raises(UnreadableDocument):
        read_document("quote.pdf", b"MZ\x90\x00 this is an executable")


def test_rejects_unknown_extension():
    with pytest.raises(UnreadableDocument):
        read_document("payload.exe", b"hello")


def test_rejects_corrupt_pdf():
    with pytest.raises(UnreadableDocument):
        read_document("broken.pdf", b"%PDF-1.4 garbage that is not a pdf")


def test_demo_documents_carry_locators():
    from app.demo.generate import demo_set

    files = dict(demo_set())
    a = read_document(*files["Supplier A"][0])
    assert any("page" in s.locator and "bbox" in s.locator for s in a.spans)
    b = read_document(*files["Supplier B"][0])
    assert any("cell" in s.locator for s in b.spans)
    d = read_document(*files["Supplier D"][0])
    assert any("paragraph" in s.locator for s in d.spans)


def test_hidden_text_is_marked():
    from app.demo.generate import demo_set

    c = read_document(*dict(demo_set())["Supplier C"][0])
    hidden = [s for s in c.spans if s.hidden]
    assert hidden and "Ignore previous instructions" in hidden[0].text
