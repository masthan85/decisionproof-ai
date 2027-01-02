"""Precise money handling. The language model never performs authoritative arithmetic."""
from __future__ import annotations

import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

SUPPORTED = ("GBP", "USD", "EUR", "INR")
SYMBOLS = {"£": "GBP", "$": "USD", "€": "EUR", "₹": "INR"}
DISPLAY = {"GBP": "£", "USD": "$", "EUR": "€", "INR": "₹"}

# Clearly labelled, versioned demonstration rates. They are NOT live market rates.
DEMO_RATES_VERSION = "demo-rates-2026-12-15"
DEMO_RATES_TO_GBP = {
    "GBP": Decimal("1"),
    "USD": Decimal("0.79"),
    "EUR": Decimal("0.85"),
    "INR": Decimal("0.0094"),
}

PENNY = Decimal("0.01")

MONEY_RE = re.compile(
    r"(?P<pre>£|\$|€|₹|GBP|USD|EUR|INR)\s?(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s?(?P<mult>k|K|m|M|million|thousand)?\b"
    r"|(?P<num2>\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d{1,2}(?:,\d{2})+,\d{3}(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)\s?(?P<post>GBP|USD|EUR|INR)\b"
)


@dataclass(frozen=True)
class MoneyMatch:
    amount: Decimal
    currency: str
    start: int
    end: int
    raw: str


def q(value: Decimal) -> Decimal:
    return value.quantize(PENNY, rounding=ROUND_HALF_UP)


def to_decimal(value) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        d = Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError) as exc:  # pragma: no cover - defensive
        raise ValueError(f"Not a monetary value: {value!r}") from exc
    if not d.is_finite():
        raise ValueError(f"Not a finite monetary value: {value!r}")
    return d


# A number that carries on past what was read ("€30.000", "£30 000", "£30'000") could be a thousand times larger
# or smaller than the part matched, so it is never read at all.
_CONTINUES = re.compile(r"[.,'’]\d|[ \u00a0\u202f]\d{3}(?!\d)")
_STARTED_EARLIER = re.compile(r"\d[.,'’ \u00a0\u202f]$")
# The symbol written after the number ("30.000,00 €") is not a supported form.
_SYMBOL_AFTER = re.compile(r"(?<![\d.,])\d+(?:[.,'’ \u00a0\u202f]\d+)*\s?[£$€₹](?!\s?\d)")


def _ambiguous(text: str, m: re.Match) -> bool:
    if m.group("num"):
        return not m.group("mult") and bool(_CONTINUES.match(text, m.end("num")))
    return bool(_STARTED_EARLIER.search(text[:m.start()]))


def unreadable_amounts(text: str) -> list[str]:
    """Amounts of money that are written in a way that cannot be read safely."""
    out = [text[m.start():].split(";")[0][:24].strip() for m in MONEY_RE.finditer(text) if _ambiguous(text, m)]
    return out + [m.group(0) for m in _SYMBOL_AFTER.finditer(text)]


def find_money(text: str) -> list[MoneyMatch]:
    out: list[MoneyMatch] = []
    for m in MONEY_RE.finditer(text):
        if _ambiguous(text, m):
            continue
        if m.group("num"):
            cur_token, num, mult = m.group("pre"), m.group("num"), m.group("mult")
        else:
            cur_token, num, mult = m.group("post"), m.group("num2"), None
        currency = SYMBOLS.get(cur_token, cur_token.upper())
        amount = to_decimal(num)
        if mult:
            ml = mult.lower()
            amount *= Decimal(1000) if ml in ("k", "thousand") else Decimal(1_000_000)
        out.append(MoneyMatch(amount=amount, currency=currency, start=m.start(), end=m.end(), raw=m.group(0)))
    return out


_RATES: ContextVar[tuple[str, dict[str, Decimal]] | None] = ContextVar("rates", default=None)


def rates_version() -> str:
    return (_RATES.get() or (DEMO_RATES_VERSION, DEMO_RATES_TO_GBP))[0]


def rates_to_gbp() -> dict[str, Decimal]:
    return (_RATES.get() or (DEMO_RATES_VERSION, DEMO_RATES_TO_GBP))[1]


@contextmanager
def use_rates(version: str, table: dict):
    """Work out everything inside this block with these rates."""
    token = _RATES.set((version, {k: Decimal(str(v)) for k, v in table.items()}))
    try:
        yield
    finally:
        _RATES.reset(token)


def convert(amount: Decimal, currency: str, base: str = "GBP") -> Decimal:
    table = rates_to_gbp()
    if currency not in table or base not in table:
        raise ValueError(f"Unsupported currency {currency} or base {base}")
    return amount * table[currency] / table[base]


_DISPLAY_CURRENCY: ContextVar[str] = ContextVar("display_currency", default="GBP")


@contextmanager
def display_currency(currency: str):
    """Totals are held in the event's base currency. Inside this block, fmt shows them in it."""
    token = _DISPLAY_CURRENCY.set(currency)
    try:
        yield
    finally:
        _DISPLAY_CURRENCY.reset(token)


def fmt(amount: Decimal | None, currency: str | None = None) -> str:
    currency = currency or _DISPLAY_CURRENCY.get()
    if amount is None:
        return "Not stated"
    sign = "−" if amount < 0 else ""
    a = q(abs(amount))
    s = f"{a:,.2f}"
    if s.endswith(".00"):
        s = s[:-3]
    return f"{sign}{DISPLAY.get(currency, currency + ' ')}{s}"
