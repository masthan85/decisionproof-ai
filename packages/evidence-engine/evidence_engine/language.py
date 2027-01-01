"""Shared wording rules. Extraction, the provenance gate and the challenger must agree on what wording means.

The rule of this module: when wording makes a figure anything less than a firm, full-term price, say so,
so that the figure is asked about instead of being counted. Failing safe means an unknown, never a guess.
"""
import re

INCLUDED = re.compile(r"\binclud(ed|es|ing)\b|\binclusive\b|\bat no (extra|additional) (cost|charge)\b|\bno charge\b|"
                      r"\bcovered (within|by|under|in)\b|\bpart of the (package|price|subscription|licence|license)\b|"
                      r"\bfree of charge\b|\bwithout charge\b|\bno (?:separate|additional|extra) (?:charge|cost|fee)\b", re.I)
NOT_INCLUDED = re.compile(r"\bnot\s+(?:\w+\s+){0,2}(?:included|covered|part of)\b|\bexclud(?:ed|es|ing)\b|\bexclusive of\b|"
                          r"\bcharged separately\b|\bat (?:extra|additional) cost\b|(?<!no )\bextra charges?\b|\bon top\b|"
                          r"\bis extra\b|\bare extra\b|\bbilled separately\b|\bseparately priced\b", re.I)
EXCLUSION_WORD = re.compile(r"\bexclud(?:ing|es|ed)\b|\bexclusive of\b|\bbut not\b|\bwithout\b|\bexcept\b", re.I)

# Wording that makes a stated figure provisional. Each entry: (name, pattern, plain explanation).
QUALIFIERS = [
    ("range", re.compile(r"\bbetween\b.{0,40}\band\b|[£$€₹]\s?[\d,.]+\s?[kKmM]?\s?(?:-|–|—|to)\s?[£$€₹]?\s?[\d,.]+", re.I),
     "a range, not a single price"),
    ("unit_rate", re.compile(r"\bper\s+(?:named\s+|active\s+|concurrent\s+)?(?:user|seat|head|person|licen[cs]e|terabyte|tb|gb|"
                             r"gigabyte|day|hour|site|device|transaction|document|record|instance|server|core|node|"
                             r"endpoint|workspace|project|employee|unit|item|call|request|module)s?\b", re.I),
     "a unit rate whose quantity is not stated"),
    ("conditional", re.compile(r"\bif\b|\bsubject to\b|\bprovided (?:that)?\b|\bonly when\b|\bon condition\b|\bassuming\b|"
                               r"\bdepend(?:s|ing)? on\b|\bconditional\b|\bunless\b|\bwhere applicable\b", re.I),
     "a condition"),
    ("minimum", re.compile(r"\bminimum\b|\bat least\b|\bno less than\b|\bfrom\s+[£$€₹]|\bstarting (?:at|from)\b|\bup to\b|"
                           r"\bmaximum\b|\bcapped\b|\bor more\b", re.I),
     "a minimum, maximum or starting price"),
    ("partial_term", re.compile(r"\bfrom year \d\b|\bfrom (?:the )?(?:second|third) year\b|\bfirst (?:year|month|\d+ months|quarter)\b|\byear (?:one|1) only\b|\binitially\b|\bfor an initial\b|"
                                r"\bfor (?:the )?(?:first )?\d{1,2} months only\b|\bintroductory\b|\btrial\b|\bthen\b", re.I),
     "a price that covers only part of the term"),
    ("open_ended", re.compile(r"\bplus (?:travel|expenses|costs|disbursements)\b|\bexpenses at cost\b|\bat cost\b|"
                              r"\bplus any\b|\band any additional\b|\bwhich (?:is|are) extra\b", re.I),
     "extra charges that are not priced"),
]
_TAX = r"(?:VAT|GST|sales tax)"
_RATE = r"(?:(?:at )?\d{1,2}(?:\.\d+)?\s?% )?"
VAT_EXCLUSIVE = re.compile(
    rf"(?:\+|\b(?:plus|excl(?:uding|\.)?|exclusive of|exclude[sd]?|ex[.-]?|before|net of))\s*{_RATE}{_TAX}\b|"
    rf"\b(?:not|doesn't|don't) (?:incl(?:ude[sd]?|uding|usive of|\.)?)\s*{_RATE}{_TAX}\b|"
    rf"\b{_TAX}[ -](?:is |will be )?(?:not included|excluded|exclusive|extra|additional|payable|charged|added|to be added)\b|"
    rf"\b{_TAX} not[ -]inclusive\b|\bnot {_TAX}[ -]inclusive\b", re.I)
VAT_INCLUSIVE = re.compile(
    rf"\b(?:incl(?:uding|udes?|usive of|\.)?|inc\.?)\s*{_RATE}{_TAX}\b|\b{_TAX}[ -](?:is )?(?:included|inclusive)\b", re.I)
_TAX_IDENTIFIER = re.compile(rf"\b{_TAX} (?:registration|reg\b\.?|number|no\b\.?)", re.I)
_TAX_MENTION = re.compile(rf"\b{_TAX}\b", re.I)
UNCLEAR_TAX = "unclear VAT wording"


def tax_bases(text: str) -> set[str]:
    """How a passage says its prices treat VAT. Wording that mentions VAT but cannot be classified is unclear."""
    found: set[str] = set()
    text = _TAX_IDENTIFIER.sub(" ", text)
    # Exclusions come first, so that "not including VAT" is never read as including it.
    for pattern, basis in ((VAT_EXCLUSIVE, "excluding VAT"), (VAT_INCLUSIVE, "including VAT")):
        text, n = pattern.subn(" ", text)
        if n:
            found.add(basis)
    if _TAX_MENTION.search(text):
        found.add(UNCLEAR_TAX)
    return found
REVISION = re.compile(r"\brevis(?:ed|ion)\b|\bsupersed(?:es|ing)\b|\bupdated (?:quote|quotation|pricing|offer|proposal)\b|"
                      r"\bamended\b|\breplaces (?:our|the) (?:previous|earlier)\b", re.I)


def states_included(text: str) -> bool:
    """True only for a plain statement of inclusion. "Not included" and partial-term inclusion are not inclusion."""
    if re.fullmatch(r"(?:data )?migration\s*:\s*provided free[. ]*", text.strip(), re.I):
        return True
    if not INCLUDED.search(text) or NOT_INCLUDED.search(text):
        return False
    return not any(name == "partial_term" and pat.search(text) for name, pat, _ in QUALIFIERS)


# "Minimum" describing how long the contract runs, which is not a minimum price.
_LENGTH = r"(?:\d{1,3}|one|two|three|four|five)"
_MIN = r"\b(?:minimum|min\.)"
_NOUN = r"(?:contract|commitment|subscription|agreement|term|period|duration)"
MINIMUM_PERIOD = re.compile(
    rf"{_MIN} (?:(?:contract|commitment|subscription) )?(?:term|period|duration|commitment) (?:of |is )?"
    rf"(?P<a>{_LENGTH})[- ](?P<au>month|year)s?\b|"
    rf"{_MIN} (?:of )?(?P<b>{_LENGTH})[- ](?P<bu>month|year)s? {_NOUN}(?: {_NOUN})?\b|"
    rf"\b(?P<c>{_LENGTH})[- ](?P<cu>month|year)s? (?:minimum|min\.) {_NOUN}(?: {_NOUN})?\b", re.I)
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def without_minimum_period(text: str) -> str:
    return MINIMUM_PERIOD.sub(" ", text)


def minimum_months(text: str) -> int | None:
    found = []
    for m in MINIMUM_PERIOD.finditer(text):
        count = (m["a"] or m["b"] or m["c"]).lower()
        years = (m["au"] or m["bu"] or m["cu"]).lower() == "year"
        found.append((_WORDS.get(count) or int(count)) * (12 if years else 1))
    return max(found, default=None)


def qualifiers_in(text: str) -> list[tuple[str, str]]:
    return [(name, why) for name, pat, why in QUALIFIERS
            if pat.search(without_minimum_period(text) if name == "minimum" else text)]
