"""Shared wording rules. Extraction and the provenance gate must agree on what "included" means (defect D-009)."""
import re

INCLUDED = re.compile(r"\binclud(ed|es|ing)\b|\binclusive\b|\bat no (extra|additional) (cost|charge)\b|\bno charge\b|\bcovered (within|by|under|in)\b|\bpart of the (package|price|subscription|licence|license)\b", re.I)
NOT_INCLUDED = re.compile(r"\bnot included\b|\bexcluded\b|\bexcludes\b|\bcharged separately\b|\bat extra cost\b", re.I)
