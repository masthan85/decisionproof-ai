"""Sentences that take back, limit or qualify an offer, wherever they appear in a supplier's documents.

Clause-level rules only see the words beside a figure. "All charges are indexed to CPI" or "We do not provide
data migration" can sit anywhere, so every visible sentence is read. A match holds the result for a person.
"""
from __future__ import annotations

import re

from evidence_engine.language import VAT_EXCLUSIVE

_PATTERNS = [
    ("the price can move", r"index(?:ed|ation|-linked)|\bCPI\b|\bRPI\b|\binflation\b|\buplift\w*|\bescalat\w*|\bprice review\b|"
                           r"\bincreases? (?:annually|each year|every year)\b|\bsubject to (?:change|(?:an )?(?:annual )?review)\b"),
    ("the figure is not firm", r"\bmay (?:change|vary|increase|rise|be revised)\b|\bnot (?:a )?(?:firm|fixed|guaranteed|binding)\b|"
                               r"\bnon-binding\b|\bfor guidance only\b|\billustrative\b"),
    ("the offer may not stand", r"\bwithdrawn\b|\bexpired\b|\blapsed\b|\bno longer (?:valid|available|offered)\b|\bvoid\b"),
    ("something is not offered", r"\b(?:cannot|can ?not|unable to|not able to|do(?:es)? not|don't|doesn't|will not|won't) "
                                 r"(?:be )?(?:provided?|offer(?:ed)?|deliver(?:ed)?|supply|supplied|support(?:ed)?|meet|met|"
                                 r"comply|include[d]?)\b"),
    ("the price covers only part of the work or term", r"\bexclud\w+\b|\bcharged separately\b"),
]
# A period only matters when the sentence is about something with a price.
_PART_TERM = re.compile(r"\byears? \d+ (?:and|to|-) ?\d+\b|\b(?:first|initial) (?:\d+ )?(?:years?|months?)\b", re.I)
RESERVATIONS = [(why, re.compile(pattern, re.I)) for why, pattern in _PATTERNS]
# Tax wording is compared separately, and these phrases reassure rather than reserve.
_REASSURANCE = re.compile(r"\b(?:no|do(?:es)? not (?:include|charge)(?: any)?) hidden \w+\b", re.I)


def reservation_in(sentence: str, priced: bool = True) -> str | None:
    text = _REASSURANCE.sub(" ", VAT_EXCLUSIVE.sub(" ", sentence))
    if priced and _PART_TERM.search(text):
        return "the price covers only part of the work or term"
    return next((why for why, pattern in RESERVATIONS if pattern.search(text)), None)
