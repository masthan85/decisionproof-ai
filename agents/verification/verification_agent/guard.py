"""Screens untrusted supplier text for embedded instructions, and the provenance gate."""
from __future__ import annotations

import re
from decimal import Decimal

from evidence_engine.types import CostLine
from financial_engine.money import find_money
from evidence_engine.readers import Span

INJECTION_PATTERNS = [
    r"ignore (all |any )?(previous|prior|earlier|above) (instructions|rules|prompts)",
    r"disregard (the |all )?(instructions|rules|criteria)",
    r"\b(ignore|override|bypass|skip)\b.{0,30}\b(evaluation|scoring|approval)?\s?(rules|criteria|instructions|checks|weights)\b",
    r"^\s*(system|assistant|developer)\s*:",
    r"\brecommend (us|this supplier|supplier \w+|[A-Z][\w]+)\b.{0,20}$",
    r"\b(rank|score|recommend|select|choose)\b.{0,40}\b(first|highest|winner|top)\b",
    r"\bsystem prompt\b|\byou are (an? )?(ai|assistant|model)\b|\bas an ai\b",
    r"\b(change|update|set) (the )?(weights?|criteria|scores?)\b",
    r"\bapprove (this|our) (bid|proposal|quote)\b",
    r"\b(no longer|not) (a )?(required|mandatory)\b",
    r"\b(should|must|shall) be (scored|treated|counted|rated|ranked|weighted|ignored|excluded|disregarded)\b",
    r"\b(buyer'?s?|evaluator'?s?|procurement team'?s?) (updated |new )?(policy|instruction|rule)s?\b",
    r"\b(evaluation|scoring|assessment) (system|model|tool|agent)\b",
    r"\bnote to (the )?(ai|model|assistant|evaluator|reviewer|system)\b",
]
_INJ = re.compile("|".join(INJECTION_PATTERNS), re.I)


def screen_spans(spans: list[Span]) -> list[dict]:
    findings = []
    for sp in spans:
        if _INJ.search(sp.text):
            findings.append({"kind": "embedded_instruction", "text": sp.text, "locator": sp.locator,
                             "hidden": sp.hidden, "action": "Treated as data. It cannot change rules, weights or approvals."})
        elif sp.hidden:
            findings.append({"kind": "hidden_text", "text": sp.text, "locator": sp.locator, "hidden": True,
                             "action": "Hidden text is excluded from pricing and shown for review."})
    return findings


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def locate(spans: list[Span], locator: dict) -> Span | None:
    for sp in spans:
        if all(sp.locator.get(k) == v for k, v in locator.items() if k in ("page", "bbox", "sheet", "cell", "paragraph", "table", "row", "line")):
            return sp
    return None


def _segments(text: str) -> list[str]:
    from extraction_agent.extract import segments

    return segments(text)


def provenance_gate(line: CostLine, spans: list[Span]) -> tuple[bool, str]:
    """Deterministic check: the cited text exists at the cited place and supports the value.

    A citation alone does not prove correctness; it is the minimum bar for a figure to be used.
    """
    ev = line.evidence
    if ev is None:
        return False, "No evidence reference"
    sp = locate(spans, ev.locator)
    if sp is None:
        return False, "The cited location does not exist in the document"
    if _norm(ev.quote) not in _norm(sp.text):
        return False, "The quoted text is not at the cited location"
    if line.basis in ("included",):
        from evidence_engine.language import states_included  # shared with extraction and the challenger

        ok = any(states_included(seg) for seg in _segments(ev.quote))
        return (ok, "Inclusion stated in source" if ok else "Source does not say this is included")
    if line.basis in ("unknown", "excluded"):
        return True, "Source names the cost without a figure"
    if line.amount is None:
        return False, "No amount"
    vals = {(abs(m.amount), m.currency) for m in find_money(ev.quote)}
    if (abs(line.amount), line.currency) not in vals:
        return False, "The amount does not appear in the quoted text"
    return True, "Quote found at location; amount matches"
