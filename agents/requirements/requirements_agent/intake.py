"""Turn a plain-English business need into a draft specification and evaluation framework.

Offline and deterministic by default: every requirement is either quoted from the buyer's words
or clearly marked as proposed by DecisionProof. An optional model may suggest more, marked the same way.
"""
from __future__ import annotations

import re
from decimal import Decimal

from financial_engine.money import find_money

CAPABILITIES = [
    ("ingestion", r"\bingest\w*", "Data ingestion from existing sources"),
    ("transformation", r"\btransform\w*|\bETL\b|\bpipelines?\b", "Data transformation pipelines"),
    ("governance", r"\bgovernance\b|\blineage\b|\bdata quality\b", "Data governance, lineage and quality controls"),
    ("migration", r"\bmigrat\w*", "Migration of existing data and reports"),
    ("reporting", r"\breport\w*|\bdashboards?\b|\banalytics\b", "Reporting and dashboards"),
    ("support", r"\bsupport\b", "Ongoing support"),
    ("hosting", r"\bhost\w*|\bcloud\b", "Hosting for the contract term"),
    ("implementation", r"\bimplement\w*|\bdeliver\w*|\bbuild\b", "Implementation and go-live"),
    ("training", r"\btraining\b", "Training for users and administrators"),
    ("security", r"\bsecur\w*", "Security controls"),
]
PROPOSED = [
    ("availability", r"\bavailab\w*|\buptime\b|\bSLA\b", "Monthly availability target and service credits",
     "What availability do you need each month, and do you want service credits?"),
    ("data_residency", r"\bresiden\w*|\bUK[- ]based\b|\bUK data\b|\bdata location\b|"
     r"\bdata\b[^.]*\b(?:stored|held|kept|stay|remain|processed|hosted)\b[^.]*\bin\b", "Data stored and processed in the UK or EEA",
     "Must data stay in the UK or EEA?"),
    ("security_assurance", r"\bISO ?27001\b|\bcyber essentials\b|\bSOC ?2\b", "Independent security assurance (for example ISO 27001), with evidence",
     "Which security certifications do you require, and must suppliers provide the certificate?"),
    ("support_hours", r"\bresponse time\b|\bsupport hours\b|\b24/7\b", "Support hours and response times stated",
     "What support hours and response times do you need?"),
    ("exit", r"\bexit\b|\btermination\b|\bdata return\b", "Exit plan and return of data at no extra cost",
     "What should happen to your data, and at what cost, when the contract ends?"),
]
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
# A requirement the buyer quoted keeps the buyer's words: our own wording could say something they did not.
QUOTED_AS = {"availability": "Availability", "data_residency": "Data residency", "security_assurance": "Security assurance",
             "support_hours": "Support hours and response times", "exit": "Exit"}

# "no X", "without X or Y", "we do not need X". The negation has to govern the term itself.
_BEFORE = re.compile(r"(?:\b(?:no|without)|\b(?:do(?:es)? not|don'?t|doesn'?t) (?:need|require|want)|\bno need for)\s+"
                     r"(?:(?:any|data|further|additional|user|staff)\s+)*(?:[\w-]+(?:\s*,\s*|\s+(?:or|and|nor)\s+))*$", re.I)
_AFTER = re.compile(r"^(?:\s*(?:,|or|and|nor)\s+[\w-]+)*\s+(?:is|are|will be)?\s*"
                    r"(?:not (?:required|needed|necessary|in scope|included)\b|out of scope\b|excluded\b|not\s*(?=$|,))", re.I)
# Optional wording, like a negation, has to govern the term itself: "migration is mandatory and training is optional".
_NOT_MANDATORY = r"(?:not|n't) (?:mandatory|essential|compulsory|obligatory)"
_OPT_BEFORE = re.compile(r"(?:\boptional(?:ly)?\b|\bnice[- ]to[- ]have\b|" + _NOT_MANDATORY + r"\b)\s*:?\s*(?:(?:extra|data|user|staff|additional)\s+)*"
                         r"(?:[\w-]+(?:\s*,\s*|\s+(?:or|and)\s+))*$", re.I)
_OPT_AFTER = re.compile(r"^(?:\s*(?:,|or|and)\s+(?!with\b|plus\b|while\b)[\w-]+)*(?:\s*,?\s*which)?(?:\s+(?:is|are|would be|will be|may be))?"
                        r"(?:\s+(?:as )?an?)?\s*(?:\s(?:optional\b|nice[- ]to[- ]have\b)|" + _NOT_MANDATORY + r"\b)", re.I)
_COST_OF = re.compile(r"^\s+(?:fees?|costs?|charges?|downtime|delays?)\b", re.I)


def _mentions(text: str, pat: str) -> list[tuple[str, str]]:
    """Each mention as (status, the sentence around it): required, optional or excluded."""
    out = []
    for sentence in re.split(r"(?<!\d)[.;]|[.;](?!\d)", text):
        for clause in re.split(r"\bbut\b|\bhowever\b", sentence, flags=re.I):
            for m in re.finditer(pat, clause, re.I):
                before, after = clause[: m.start()], clause[m.end():]
                ruled_out = (_BEFORE.search(before) and not _COST_OF.match(after)) or _AFTER.match(after)
                optional = _OPT_BEFORE.search(before) or _OPT_AFTER.match(after)
                status = "excluded" if ruled_out else "optional" if optional else "required"
                out.append((status, sentence.strip()))
    return out


def _status(text: str, pat: str) -> tuple[str, str] | None:
    """One status for a requirement: a single plain mention is enough to require it."""
    found = _mentions(text, pat)
    for wanted in ("required", "optional", "excluded"):
        for status, quote in found:
            if status == wanted:
                return status, quote
    return None


_NUMBER = r"(\d+(?:\.\d+)?|" + "|".join(WORD_NUM) + ")"
_DURATION = re.compile(r"\b" + _NUMBER + r"[- ](year|month)s?\b", re.I)
_CONTRACT = r"(?:contract|term|agreement|subscription)"
_OTHER_BEFORE = re.compile(r"\b(?:within|in|after|every|notice (?:period )?of|warranty of|"
                           r"(?:extend(?:ed|able)?|extension)(?: it)?(?: by| of| for)?|(?:further|additional|extra))\s+$", re.I)
_OTHER_AFTER = re.compile(r"^[- ](?:of )?(?:implementation|notice|delivery|rollout|migration|pilot|warranty|onboarding|"
                          r"payment|response|lead|extension)\b", re.I)
_EITHER = re.compile(r"\b" + _NUMBER + r"\s*(?:or|to|/|-|and)\s*(?=" + _NUMBER + r"[- ](year|month)s?\b)", re.I)
MAX_TERM_MONTHS = 360


def _months(number: str, unit: str) -> int:
    value = number.lower()
    return round((WORD_NUM.get(value) or float(value)) * (12 if unit.lower() == "year" else 1))


_COMPOUND = re.compile(r"\b" + _NUMBER + r"[- ]years?\s*(?:,\s*|\band\s+)?" + _NUMBER + r"[- ]months?\b", re.I)


def _join_years_and_months(text: str) -> str:
    """"1 year and 6 months" is one length of 18 months, unless the months are for something else."""
    def joined(m: re.Match) -> str:
        if _OTHER_AFTER.match(m.string[m.end():].lstrip("'\u2019")):
            return m.group(0)
        return f"{_months(m.group(1), 'year') + _months(m.group(2), 'month')} months"

    return _COMPOUND.sub(joined, text)


def _contract_lengths(text: str) -> list[int]:
    """The contract length or lengths the buyer gave. Delivery, notice, payment and extension times are not it."""
    text = _join_years_and_months(text)
    named, other = [], []
    for m in _DURATION.finditer(text):
        before, after = text[: m.start()], text[m.end():]
        if _OTHER_BEFORE.search(before) or _OTHER_AFTER.match(after.lstrip("'\u2019")):
            continue
        months = _months(m.group(1), m.group(2))
        close = re.match(r"^(?:[- ][\w-]+)?[- ]" + _CONTRACT, after, re.I) or re.search(_CONTRACT + r"\b[^.;]{0,30}$", before, re.I)
        (named if close else other).append(months)
    found = named or other
    if not found:
        return []
    either = [_months(m.group(1), m.group(3)) for m in _EITHER.finditer(text)]
    options = set(named) | (set(either) | set(found) if either else set())
    return sorted(options) if len(options) > 1 else [found[0]]


def draft_spec(text: str) -> dict:
    lengths = _contract_lengths(text)
    if not all(1 <= months <= MAX_TERM_MONTHS for months in lengths):
        raise ValueError("A contract must run for between 1 month and 30 years.")
    term = lengths[-1] if lengths else 36
    users = None
    mu = re.search(r"(\d[\d,]*)\s+(users|staff|people|employees)", text, re.I)
    if mu:
        users = int(mu.group(1).replace(",", ""))
    budget = find_money(text)
    functional, excluded = [], []
    for key, pat, label in CAPABILITIES:
        found = _status(text, pat)
        if not found:
            continue
        status, qtext = found
        if status == "excluded":
            excluded.append(key)
        else:
            functional.append({"key": key, "text": label, "source": "buyer", "quote": qtext, "mandatory": status == "required"})
    nfr, questions = [], []
    for key, pat, label, question in PROPOSED:
        found = _status(text, pat)
        if not found:
            nfr.append({"key": key, "text": label, "source": "proposed", "quote": None, "mandatory": False})
            questions.append({"key": key, "question": question})
            continue
        status, qtext = found
        if status == "excluded":
            excluded.append(key)
        else:
            nfr.append({"key": key, "text": f"{QUOTED_AS[key]}: {qtext}", "source": "buyer", "quote": qtext,
                        "mandatory": status == "required"})
    for key in excluded:
        questions.append({"key": key, "question": f"You appear to rule out {key.replace('_', ' ')}. Is that right?"})
    if not lengths:
        questions.append({"key": "term", "question": "How long should the contract run? 36 months has been assumed."})
    elif len(lengths) > 1:
        listed = " and ".join(str(n) for n in lengths)
        questions.append({"key": "term", "question": f"You give more than one contract length ({listed} months). "
                          f"{term} months has been used. Which should be compared?"})
    if users is None:
        questions.append({"key": "users", "question": "How many people will use the platform?"})
    cost_categories = [k for k in ("licence", "implementation", "support", "migration", "hosting", "training")
                       if k == "licence" or any(f["key"] == k and f["mandatory"] for f in functional)]
    criteria = {
        "mode": "cost",
        "term_months": term,
        "base_currency": "GBP",
        "required_cost_categories": cost_categories,
        "weights": {"cost": "50", "technical_compliance": "20", "delivery_capability": "15", "support": "15"},
        "mandatory": [r["key"] for r in functional + nfr if r["mandatory"]],
    }
    return {
        "term_months": term,
        "term_options": lengths if len(lengths) > 1 else [],
        "users": users,
        "budget": None if not budget else {"amount": str(budget[0].amount), "currency": budget[0].currency},
        "functional": functional,
        "non_functional": nfr,
        "excluded": excluded,
        "questions": questions,
        "criteria": criteria,
    }


def normalise_weights(weights: dict) -> dict[str, Decimal]:
    w = {k: Decimal(str(v)) for k, v in weights.items()}
    if any(v < 0 for v in w.values()) or sum(w.values()) <= 0:
        raise ValueError("Weights must be non-negative and not all zero")
    return w
