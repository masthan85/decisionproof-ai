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
    ("data_residency", r"\bresiden\w*|\bUK[- ]based\b|\bUK data\b|\bdata location\b", "Data stored and processed in the UK or EEA",
     "Must data stay in the UK or EEA?"),
    ("security_assurance", r"\bISO ?27001\b|\bcyber essentials\b|\bSOC ?2\b", "Independent security assurance (for example ISO 27001), with evidence",
     "Which security certifications do you require, and must suppliers provide the certificate?"),
    ("support_hours", r"\bresponse time\b|\bsupport hours\b|\b24/7\b", "Support hours and response times stated",
     "What support hours and response times do you need?"),
    ("exit", r"\bexit\b|\btermination\b|\bdata return\b", "Exit plan and return of data at no extra cost",
     "What should happen to your data, and at what cost, when the contract ends?"),
]
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}


def _quote(text: str, pat: str) -> str | None:
    m = re.search(pat, text, re.I)
    if not m:
        return None
    start = text.rfind(".", 0, m.start()) + 1
    end = text.find(".", m.end())
    return text[start: end if end != -1 else len(text)].strip()


def draft_spec(text: str) -> dict:
    term = 36
    m = re.search(r"(\d+|one|two|three|four|five)[- ]years?", text, re.I)
    if m:
        v = m.group(1).lower()
        term = 12 * (WORD_NUM.get(v) or int(v))
    m2 = re.search(r"(\d+)[- ]months?", text, re.I)
    if m2:
        term = int(m2.group(1))
    users = None
    mu = re.search(r"(\d[\d,]*)\s+(users|staff|people|employees)", text, re.I)
    if mu:
        users = int(mu.group(1).replace(",", ""))
    budget = find_money(text)
    functional = []
    for key, pat, label in CAPABILITIES:
        qtext = _quote(text, pat)
        if qtext:
            functional.append({"key": key, "text": label, "source": "buyer", "quote": qtext, "mandatory": True})
    nfr, questions = [], []
    for key, pat, label, question in PROPOSED:
        qtext = _quote(text, pat)
        if qtext:
            nfr.append({"key": key, "text": label, "source": "buyer", "quote": qtext, "mandatory": True})
        else:
            nfr.append({"key": key, "text": label, "source": "proposed", "quote": None, "mandatory": False})
            questions.append({"key": key, "question": question})
    if users is None:
        questions.append({"key": "users", "question": "How many people will use the platform?"})
    cost_categories = [k for k in ("licence", "implementation", "support", "migration", "hosting", "training")
                       if k == "licence" or any(f["key"] == k for f in functional)]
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
        "users": users,
        "budget": None if not budget else {"amount": str(budget[0].amount), "currency": budget[0].currency},
        "functional": functional,
        "non_functional": nfr,
        "questions": questions,
        "criteria": criteria,
    }


def normalise_weights(weights: dict) -> dict[str, Decimal]:
    w = {k: Decimal(str(v)) for k, v in weights.items()}
    if any(v < 0 for v in w.values()) or sum(w.values()) <= 0:
        raise ValueError("Weights must be non-negative and not all zero")
    return w
