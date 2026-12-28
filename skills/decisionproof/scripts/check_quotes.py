#!/usr/bin/env python3
"""Check cited supplier figures against their source text, then compare the totals.

Usage: python check_quotes.py quotes.json

A figure counts only if its quote is in the source file and the whole line states one firm price for that
cost. Anything else is unknown, never zero. Standard library only; no network. Exit codes: 0 a supplier can
be recommended, 1 the evidence does not support one, 2 the input could not be read.
"""
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

MONEY = re.compile(r"(?:(£|€|\$|\b(?:GBP|EUR|USD|INR)\b|₹)\s?)(\d[\d,]*(?:\.\d+)?)")
SYMBOLS = {"£": "GBP", "€": "EUR", "$": "USD", "₹": "INR"}
HEDGES = re.compile(
    r"\b(estimat\w*|approx\w*|about|around|circa|from|up to|to be confirmed|tbc|tbd|per|annual\w*|monthly|yearly|"
    r"each|if|unless|subject to|depend\w*|excluding|excluded|not|between|at least|minimum|maximum|indicative|"
    r"optional|additional|extra|plus)\b|\d\s*(?:-|–|—|\bto\b)\s*\d", re.IGNORECASE)


def squash(text):
    return " ".join(text.split())


def check(category, entry, currency, root):
    """Return (amount, None), or (None, reason) when the source does not support the entry."""
    if entry is None:
        return None, None
    source = (root / entry["source"]).resolve()
    if root not in source.parents or not source.is_file():
        return None, "source file not found in the quotes folder"
    quote = squash(entry["quote"])
    lines = [s for s in map(squash, source.read_text(encoding="utf-8").splitlines()) if quote and quote in s]
    if not lines:
        return None, "quote is not on any line of the source"
    included = entry.get("included") is True
    amount = None if included else Decimal(str(entry["amount"]))
    if amount is not None and (not amount.is_finite() or amount < 0):
        return None, "amount must be zero or more"
    for text in lines:
        if category.lower() not in text.lower():
            return None, f"the line does not name {category}"
        if HEDGES.search(text):
            return None, "the line is conditional, partial, a range or a rate"
        if included:
            if not re.search(r"\binclude[ds]?\b|\bincluding\b", text, re.IGNORECASE):
                return None, "the line does not say the cost is included"
            continue
        money = MONEY.findall(text)
        if len(money) != 1:
            return None, "the line must state exactly one price, with its currency"
        symbol, number = money[0]
        if SYMBOLS.get(symbol, symbol) != currency:
            return None, f"the price is not in {currency}"
        if Decimal(number.rstrip(",").replace(",", "")) != amount:
            return None, "the amount differs from the one in the line"
    return (Decimal(0) if included else amount), None


def compare(spec, root):
    currency, required, suppliers = spec["currency"], spec["required"], spec["suppliers"]
    if not required or not suppliers:
        raise ValueError("required and suppliers must not be empty")
    known, unknown, rejected = {}, {}, []
    for name, costs in suppliers.items():
        known[name], unknown[name] = Decimal(0), []
        for category in required:
            amount, reason = check(category, costs.get(category), currency, root)
            if reason:
                rejected.append({"supplier": name, "category": category, "reason": reason})
            if amount is None:
                unknown[name].append(category)
            else:
                known[name] += amount

    complete = {name: known[name] for name in suppliers if not unknown[name]}
    out = {"currency": currency, "verdict": "insufficient_evidence", "recommended": None,
           "totals": {n: str(v) for n, v in complete.items()},
           "known_so_far": {n: str(known[n]) for n in suppliers if unknown[n]},
           "unknown": {n: u for n, u in unknown.items() if u}, "break_even": [], "rejected": rejected}
    if not complete:
        return out
    best = min(complete.values())
    leaders = [n for n, v in complete.items() if v == best]
    # An unknown cost is at least zero, so a supplier already above the best total cannot win.
    out["break_even"] = [{"supplier": n, "against": leaders[0], "unknown": unknown[n],
                          "wins_only_if_under": str(best - known[n])}
                         for n in suppliers if unknown[n] and known[n] <= best]
    if not out["break_even"]:
        out["verdict"] = "tie" if len(leaders) > 1 else "recommendation"
        out["recommended"] = None if len(leaders) > 1 else leaders[0]
    return out


def main():
    try:
        path = Path(sys.argv[1]).resolve()
        out = compare(json.loads(path.read_text(encoding="utf-8")), path.parent)
    except (IndexError, OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError) as e:
        print(json.dumps({"error": f"{type(e).__name__}: {e}"}))
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0 if out["verdict"] == "recommendation" else 1


if __name__ == "__main__":
    sys.exit(main())
