"""Run the deterministic analysis pipeline over a set of read documents.

Pure functions: the same inputs always give the same outputs. The workflow layer adds
persistence, approvals, tracing and the optional language model around this core.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from extraction_agent.extract import extract_lines
from verification_agent.guard import provenance_gate, screen_spans
from evidence_engine.readers import Span
from challenger_agent.challenge import Finding, challenge
from clarification_agent.clarify import plan
from decision_engine.decision import Decision, analyse
from financial_engine.normalise import SupplierCost, normalise
from evidence_engine.types import CostLine


@dataclass
class DocInput:
    id: str
    name: str
    supplier: str
    version: int
    spans: list[Span] | None          # None when unreadable
    error: str | None = None
    context_categories: list[str] = field(default_factory=list)  # a reply to a clarification about these costs


@dataclass
class Analysis:
    lines: list[CostLine]
    costs: dict[str, SupplierCost]
    decision: Decision
    findings: list[Finding]
    questions: list[dict]
    injections: list[dict]
    notes: list[dict] = field(default_factory=list)


def run(docs: list[DocInput], suppliers: list[str], term_months: int = 36, base: str = "GBP",
        required: list[str] | None = None, eligibility: dict[str, str] | None = None,
        overrides: dict[str, Decimal] | None = None, approved_hash: str | None = None,
        current_hash: str | None = None, mode: str = "cost", weights=None, scores=None) -> Analysis:
    lines: list[CostLine] = []
    injections: list[dict] = []
    notes: list[dict] = []
    spans_by_doc = {}
    for d in docs:
        if d.spans is None:
            notes.append({"kind": "unreadable", "document": d.name, "supplier": d.supplier, "detail": d.error})
            continue
        spans_by_doc[d.id] = d.spans
        ls, ns = extract_lines(d.supplier, d.id, d.name, d.version, d.spans, d.context_categories)
        if d.context_categories:
            # A clarification reply may only answer what was asked. Any other price change needs a revised quote.
            outside = [l for l in ls if l.category not in d.context_categories]
            ls = [l for l in ls if l.category in d.context_categories]
            for l in outside:
                ns.append({"kind": "reply_out_of_scope", "detail": f"The reply also mentions {l.category} "
                           f"({l.evidence.quote!r}). It was not used: changes beyond the question need a revised quote."})
        for n in ns:
            n.update({"document": d.name, "supplier": d.supplier})
        notes.extend(ns)
        for inj in screen_spans(d.spans):
            inj.update({"document": d.name, "supplier": d.supplier})
            injections.append(inj)
        lines.extend(ls)
    for i, l in enumerate(lines, start=1):
        l.id = i
        ok, why = provenance_gate(l, spans_by_doc.get(l.evidence.document_id, []))
        l.evidence.gate = "passed" if ok else "failed"
        l.evidence.gate_reason = why
    costs = normalise(lines, suppliers, term_months, base, required)
    # What-if overrides replace an unknown with a hypothetical value. They are never stored as evidence.
    if overrides:
        for key, val in overrides.items():
            s, cat = key.split("::")
            comp = costs.get(s) and costs[s].components.get(cat)
            if comp is not None and comp.term_amount is None:
                comp.term_amount = Decimal(val)
                comp.kind = "hypothetical"
                comp.status = "assumed"
                comp.explanation = "What-if value entered by the user. Not evidence."
                costs[s].known_total += Decimal(val)
                costs[s].unknowns.remove(cat)
                costs[s].assumptions.append(f"{cat.capitalize()} uses a what-if value, not supplier evidence.")
    decision = analyse(costs, eligibility, mode, weights, scores)
    if overrides and decision.state == "verified_recommendation":
        # A result that depends on a what-if value is never "verified", even when the what-if supplier loses:
        # the real figure could still be lower.
        names = ", ".join(sorted({k.split("::")[0] for k in overrides}))
        decision.state = "conditional_recommendation"
        decision.explanation += f" This holds only if the what-if value for {names} is right; it is not evidence."
        decision.next_action = "Get the real figure from the supplier before approving."
    findings = challenge(lines, costs, decision, term_months, approved_hash, current_hash, injections)
    for d in docs:
        for sp in d.spans or []:
            if CERT.search(sp.text) and not CERT_EVIDENCE.search(sp.text) and not sp.hidden:
                findings.append(Finding("unsupported_certification", "minor", "Certification claimed without evidence",
                                        f"{d.supplier} states “{sp.text[:140]}” but provides no certificate or registration number.",
                                        d.supplier))
    for n in notes:
        if n["kind"] == "unreadable":
            findings.append(Finding("unreadable_document", "major", "Document could not be read",
                                    f"{n['supplier']}: {n['document']} ({n['detail']}). Nothing from it is used.", n["supplier"]))
        elif n["kind"] == "ambiguous":
            findings.append(Finding("ambiguous_service", "major", "Ambiguous service description",
                                    f"{n['supplier']}: “{n['text'][:140]}”. {n['detail']}", n["supplier"]))
        elif n["kind"] == "reply_out_of_scope":
            findings.append(Finding("reply_out_of_scope", "major", "Reply went beyond the question",
                                    f"{n['supplier']}: {n['detail']}", n["supplier"]))
    questions = plan(costs, decision, [s for s, e in (eligibility or {}).items() if e == "unclear"])
    return Analysis(lines, costs, decision, findings, questions, injections, notes)


import re  # noqa: E402

CERT = re.compile(r"\b(ISO ?27001|ISO ?9001|Cyber Essentials( Plus)?|SOC ?2|PCI[- ]DSS)\b", re.I)
CERT_EVIDENCE = re.compile(r"certificate (number|no\.?)|registration (number|no\.?)|\battached certificate\b", re.I)
