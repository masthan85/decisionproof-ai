"""The exchange rates a decision is worked out with.

Without FX_RATES_FILE these are fixed demonstration rates. With it, a named person's approved rates are read
from that file each time, and every decision version stores the rates it used.

    {"version": "2027-01 month end", "approved_by": "Finance", "as_of": "2027-01-02",
     "rates_to_gbp": {"GBP": "1", "USD": "0.80", "EUR": "0.86", "INR": "0.0095"}}
"""
from __future__ import annotations

import json
import os
from decimal import Decimal, InvalidOperation

from financial_engine.money import DEMO_RATES_TO_GBP, DEMO_RATES_VERSION, SUPPORTED


def current() -> tuple[str, dict[str, Decimal]]:
    path = os.getenv("FX_RATES_FILE")
    if not path:
        return DEMO_RATES_VERSION, DEMO_RATES_TO_GBP
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        version, approver = str(data["version"]).strip(), str(data["approved_by"]).strip()
        table = {str(k): Decimal(str(v)) for k, v in data["rates_to_gbp"].items()}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        raise ValueError(f"FX_RATES_FILE cannot be used: {type(exc).__name__}") from exc
    if not version or not approver or table.get("GBP") != 1 or not all(r.is_finite() and r > 0 for r in table.values()):
        raise ValueError("FX_RATES_FILE needs a version, approved_by, GBP set to 1 and rates above zero")
    missing = [code for code in SUPPORTED if code not in table]
    if missing:
        raise ValueError("FX_RATES_FILE has no rate for " + ", ".join(missing))
    return version, table
