"""Deterministic, rule-based extraction of commercial cost lines from document spans.

This works offline and is the default. An optional language-model extractor can propose
additional lines, but every proposed line must pass the same provenance gate before use.
"""
from __future__ import annotations

import re
from decimal import Decimal

from ..engine.types import CostLine, Evidence
from ..money import find_money
from .readers import Span

CATEGORY_TERMS = [
    ("migration", r"\b(data\s+)?migrat\w*"),
    ("implementation", r"\bimplementation\b|\bset[- ]?up\b|\bonboarding\b|\bconfiguration\b|\bdeployment\b"),
    ("support", r"\bsupport\b|\bmaintenance\b"),
    ("hosting", r"\bhosting\b|\binfrastructure\b|\bcloud\s+(?:costs?|fees?|charges?)\b"),
    ("training", r"\btraining\b"),
    ("exit", r"\bexit\b|\btermination\b|\boffboarding\b"),
    ("discount", r"\bdiscount\b"),
    ("licence", r"\blicen[cs]e\b|\bsubscription\b|\bplatform fee\b|\bcontract value\b|\bfixed price\b"),
]
# phrases
INCLUDED = re.compile(r"\binclud(ed|es|ing)\b|\binclusive\b|\bat no (extra|additional) (cost|charge)\b|\bno charge\b|\bcovered (within|by|under|in)\b|\bpart of the (package|price|subscription|licence|license)\b", re.I)
NOT_INCLUDED = re.compile(r"\bnot included\b|\bexcluded\b|\bexcludes\b|\bcharged separately\b|\bat extra cost\b", re.I)
UNKNOWN = re.compile(r"\bto be confirmed\b|\bTBC\b|\bTBD\b|\bto be agreed\b|\bafter discovery\b|\bon request\b|\bpending\b|\bPOA\b", re.I)
PER_YEAR = re.compile(r"per\s+(year|annum)|\bannual(ly)?\b|\bp\.?a\.?\b|/\s?(yr|year)|\ba year\b|\byearly\b", re.I)
PER_MONTH = re.compile(r"per\s+month|\bmonthly\b|/\s?(mo|month)\b|\bpcm\b|\ba month\b", re.I)
ONE_TIME = re.compile(r"one[- ]?off|one[- ]?time|\bfixed\b|\bonce\b|\bsingle payment\b", re.I)
TERM = re.compile(r"(\d{1,3})[- ]month|\bover (three|two|four|five|\d) years\b|\btotal contract value\b|\bfor the term\b|\bthree-year\b", re.I)
ESTIMATE = re.compile(r"\bestimat\w*|\bapprox\w*|\bindicative\b|\baround\b|\bc\.\s?\d", re.I)
FROM = re.compile(r"\bfrom\s+[£$€₹]|\bstarting at\b|\bup to\b", re.I)
SUBJECT = re.compile(r"\bsubject to\b|\bconditional\b|\bdepend(s|ing) on\b", re.I)
OPTIONAL = re.compile(r"\boptional\b|\bif required\b|\badd-on\b", re.I)
ESCALATION = re.compile(r"(?:increase|rise|uplift|escalat\w*)[^%]{0,30}?(\d{1,2}(?:\.\d+)?)\s?%", re.I)
WORDS_YEARS = {"two": 2, "three": 3, "four": 4, "five": 5}


def categories_in(text: str) -> list[str]:
    found = []
    for cat, pat in CATEGORY_TERMS:
        if re.search(pat, text, re.I):
            found.append(cat)
    # "fixed price" or "contract value" names the licence only when no specific service is named:
    # "fixed price for data migration is £7,500" is a migration cost, not a licence.
    if "licence" in found and len(found) > 1 and not re.search(r"\blicen[cs]e\b|\bsubscription\b|\bplatform fee\b", text, re.I):
        found.remove("licence")
    # keep order of appearance
    found.sort(key=lambda c: re.search(dict(CATEGORY_TERMS)[c], text, re.I).start())
    return found


def basis_of(text: str) -> str:
    if PER_MONTH.search(text):
        return "per_month"
    if PER_YEAR.search(text):
        return "per_year"
    if TERM.search(text):
        return "per_term"
    if ONE_TIME.search(text):
        return "one_time"
    return "one_time"


def stated_term_months(text: str) -> int | None:
    m = TERM.search(text)
    if not m:
        return None
    if m.group(1):
        return int(m.group(1))
    if m.group(2):
        w = m.group(2).lower()
        return 12 * (WORDS_YEARS.get(w) or int(w))
    if "three-year" in m.group(0).lower():
        return 36
    return None


def extract_lines(supplier: str, doc_id: str, doc_name: str, version: int, spans: list[Span],
                  context_categories: list[str] | None = None) -> tuple[list[CostLine], list[dict]]:
    """Return cost lines and notes (ambiguities, hidden text skipped).

    context_categories: for a reply to a clarification, the costs that were asked about. A reply line
    with a figure but no cost name is read as answering that question, and is labelled so.
    """
    lines: list[CostLine] = []
    notes: list[dict] = []
    for sp in spans:
        text = sp.text
        if sp.hidden:
            notes.append({"kind": "hidden_text", "locator": sp.locator, "text": text})
            continue
        cats = categories_in(text)
        contextual = False
        if cats and context_categories and set(cats) & set(context_categories):
            cats = [c for c in cats if c in context_categories]
        if not cats and context_categories and len(context_categories) == 1 and (find_money(text) or INCLUDED.search(text)):
            cats, contextual = list(context_categories), True
        if not cats:
            continue
        monies = find_money(text)
        ev = Evidence(document_id=doc_id, document_name=doc_name, document_version=version,
                      locator=sp.locator, quote=text, method=sp.method)
        quals = []
        if ESTIMATE.search(text):
            quals.append("estimated")
        if FROM.search(text):
            quals.append("from")
        if SUBJECT.search(text):
            quals.append("conditional")
        if OPTIONAL.search(text):
            quals.append("optional")
        esc = ESCALATION.search(text)

        if UNKNOWN.search(text) and not monies:
            for c in cats:
                lines.append(CostLine(supplier, c, "unknown", None, "GBP", quals, _copy(ev), status="requires_clarification",
                                      note="The supplier names this cost but gives no figure."))
            continue
        if NOT_INCLUDED.search(text) and not monies:
            for c in cats:
                lines.append(CostLine(supplier, c, "excluded", None, "GBP", quals, _copy(ev), status="missing",
                                      note="Stated as not included, and no price is given."))
            continue
        if not monies:
            if INCLUDED.search(text):
                for c in cats:
                    if c == "licence" and len(cats) > 1:
                        continue  # "fixed price ... includes X" names the licence, it does not include it
                    lines.append(CostLine(supplier, c, "included", Decimal("0"), "GBP", quals, _copy(ev), status="verified",
                                          note="Stated as included."))
            continue
        # Money present: assign the first amount to the first category.
        money = monies[0]
        if len(cats) > 1 and not INCLUDED.search(text):
            notes.append({"kind": "ambiguous", "locator": sp.locator, "text": text,
                          "detail": f"One price covers {', '.join(cats)}; assigned to {cats[0]} and flagged."})
        cat = cats[0]
        if cat == "licence" and INCLUDED.search(text):
            # e.g. "Fixed price of £150,000 for 36 months, all services included"
            for c in ("implementation", "support", "migration", "hosting"):
                if re.search(dict(CATEGORY_TERMS)[c], text, re.I) or re.search(r"\ball services\b", text, re.I):
                    lines.append(CostLine(supplier, c, "included", Decimal("0"), "GBP", quals, _copy(ev), status="verified",
                                          note="Stated as included in the fixed price."))
        b = basis_of(text)
        amount = money.amount
        if cat == "discount" or re.search(r"\bdiscount\b", text, re.I):
            amount = -abs(amount)
            cat = "discount"
        status = "verified"
        if "estimated" in quals or "from" in quals or "conditional" in quals:
            status = "assumed"
        line = CostLine(supplier, cat, b, amount, money.currency, quals, _copy(ev),
                        term_months=stated_term_months(text) if b == "per_term" else None,
                        escalation_pct=Decimal(esc.group(1)) if esc else None, status=status)
        if contextual:
            line.note = "Read as the answer to the clarification about this cost."
        lines.append(line)
    return lines, notes


def _copy(ev: Evidence) -> Evidence:
    return Evidence(**ev.to_dict())
