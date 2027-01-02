"""Run the deterministic analysis pipeline over a set of read documents.

Pure functions: the same inputs always give the same outputs. The workflow layer adds
persistence, approvals, tracing and the optional language model around this core.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import functools
import inspect

from dataclasses import dataclass, field
from decimal import Decimal

from extraction_agent.extract import extract_lines
from verification_agent.guard import provenance_gate, screen_spans
from evidence_engine.readers import Span
from challenger_agent.challenge import BLOCKING, Finding, challenge, reread
from clarification_agent.clarify import plan
from decision_engine.decision import Decision, analyse
from financial_engine.normalise import SupplierCost, normalise
from evidence_engine.language import REVISION, UNCLEAR_TAX, tax_bases
from evidence_engine.types import CostLine
from financial_engine.money import display_currency

from .tracing import mask, span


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
    base: str = "GBP"
    criteria_approved: bool = False
    rates_version: str = ""


def _in_base_currency(fn):
    signature = inspect.signature(fn)

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        bound = signature.bind(*args, **kwargs)
        bound.apply_defaults()
        with display_currency(bound.arguments["base"]):
            return fn(*args, **kwargs)
    return wrapper


def _engine_version() -> str:
    """A fingerprint of the code that decides, so a stored decision can say which code produced it."""
    import decision_engine
    import challenger_agent
    import evidence_engine
    import extraction_agent
    import financial_engine
    import verification_agent

    files = [Path(__file__)]
    for package in (challenger_agent, decision_engine, evidence_engine, extraction_agent, financial_engine, verification_agent):
        files += sorted(Path(package.__file__).parent.glob("*.py"))
    digest = hashlib.sha256()
    for f in files:
        digest.update(f.read_text(encoding="utf-8").encode())  # text mode: the same on Windows and Linux
    return digest.hexdigest()[:12]


ENGINE_VERSION = _engine_version()


@_in_base_currency
def run(docs: list[DocInput], suppliers: list[str], term_months: int = 36, base: str = "GBP",
        required: list[str] | None = None, eligibility: dict[str, str] | None = None,
        overrides: dict[str, Decimal] | None = None, approved_hash: str | None = None,
        current_hash: str | None = None, mode: str = "cost", weights=None, scores=None,
        event_id: int | None = None, firm_only: bool = False) -> Analysis:
    """One analysis. Each step is its own span, so a trace shows the run step by step."""
    lines: list[CostLine] = []
    injections: list[dict] = []
    notes: list[dict] = []
    tax_basis: dict[str, set[str]] = {}
    spans_by_doc = {}
    for d in docs:
        if d.spans is None:
            replaced = any(o.spans is not None and (o.supplier, o.name) == (d.supplier, d.name) and o.version > d.version
                           for o in docs)
            notes.append({"kind": "unreadable", "document": d.name, "supplier": d.supplier, "detail": d.error,
                          "replaced": replaced})
            continue
        spans_by_doc[d.id] = d.spans
        with span("agent.extraction", "AGENT", event_id, **{"decisionproof.document": mask(d.name),
                  "decisionproof.supplier": mask(d.supplier), "decisionproof.passages": len(d.spans)}) as sp:
            ls, ns = extract_lines(d.supplier, d.id, d.name, d.version, d.spans, d.context_categories)
            sp.set_attribute("decisionproof.cost_lines", len(ls))
        # Only a document that says it is a revision (or a reply to a question) may supersede earlier figures.
        head = d.name + " " + " ".join(x.text for x in d.spans[:6])
        if d.context_categories or REVISION.search(head):
            for l in ls:
                l.qualifiers.append("revision")
        stated_here = set().union(*(tax_bases(x.text) for x in d.spans if not x.hidden))
        if stated_here:
            tax_basis.setdefault(d.supplier, set()).update(stated_here)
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
        with span("guardrail.instruction_screen", "GUARDRAIL", event_id, **{"decisionproof.supplier": mask(d.supplier)}) as sp:
            found = screen_spans(d.spans)
            sp.set_attribute("decisionproof.instructions_found", len(found))
            sp.set_attribute("decisionproof.action", "recorded and ignored" if found else "none")
        for inj in found:
            inj.update({"document": d.name, "supplier": d.supplier})
            injections.append(inj)
        lines.extend(ls)
    with span("guardrail.provenance_gate", "GUARDRAIL", event_id, **{"decisionproof.lines": len(lines)}) as sp:
        for i, l in enumerate(lines, start=1):
            l.id = i
            ok, why = provenance_gate(l, spans_by_doc.get(l.evidence.document_id, []))
            l.evidence.gate = "passed" if ok else "failed"
            l.evidence.gate_reason = why
        sp.set_attribute("decisionproof.gate_failures", sum(1 for l in lines if l.evidence.gate == "failed"))
    with span("tool.financial_normalisation", "TOOL", event_id, **{"decisionproof.term_months": term_months,
              "decisionproof.base_currency": base}) as sp:
        # Budget comparisons can display provisional estimates. Award workflows
        # require a firm price. Preserve the evidence and rate for review.
        if firm_only:
            for line in lines:
                if "estimated" in line.qualifiers and line.amount is not None:
                    line.amount, line.basis, line.status = None, "unknown", "requires_clarification"
                    line.note = "Estimated price only. Confirm the full fixed charge before award."
        costs = normalise(lines, suppliers, term_months, base, required)
        sp.set_attribute("decisionproof.unknown_costs", sum(len(c.unknowns) for c in costs.values()))
    # What-if overrides replace an unknown with a hypothetical value. They are never stored as evidence.
    if overrides:
        for key, val in overrides.items():
            s, cat = key.split("::")
            comp = costs.get(s) and costs[s].components.get(cat)
            if comp is not None and comp.term_amount is None and comp.kind == "unknown":
                comp.term_amount = Decimal(val)
                comp.kind = "hypothetical"
                comp.status = "assumed"
                comp.explanation = "What-if value entered by the user. Not evidence."
                costs[s].known_total += Decimal(val)
                costs[s].unknowns.remove(cat)
                costs[s].assumptions.append(f"{cat.capitalize()} uses a what-if value, not supplier evidence.")
    with span("tool.decision_engine", "TOOL", event_id, **{"decisionproof.mode": mode,
              "decisionproof.what_if": bool(overrides)}) as sp:
        decision = analyse(costs, eligibility, mode, weights, scores)
        sp.set_attribute("decisionproof.state", decision.state)
        sp.set_attribute("decisionproof.thresholds_that_can_change_winner",
                         sum(1 for t in decision.thresholds if t.can_change_winner))
    if overrides and decision.state == "verified_recommendation":
        # A result that depends on a what-if value is never "verified", even when the what-if supplier loses:
        # the real figure could still be lower.
        names = ", ".join(sorted({k.split("::")[0] for k in overrides}))
        decision.state = "conditional_recommendation"
        decision.explanation = (decision.explanation.replace(" Every figure in its total is cited and no open gap can change the result.", "")
                                + f" This holds only if the what-if value for {names} is right; it is not evidence.")
        decision.next_action = "Get the real figure from the supplier before approving."
    with span("agent.challenger", "EVALUATOR", event_id) as challenger_span:
        findings = challenge(lines, costs, decision, term_months, approved_hash, current_hash, injections, base=base)
        for d in docs:
            for sp in d.spans or []:
                if CERT.search(sp.text) and not CERT_EVIDENCE.search(sp.text) and not sp.hidden:
                    findings.append(Finding("unsupported_certification", "minor", "Certification claimed without evidence",
                                            f"{d.supplier} states “{sp.text[:140]}” but provides no certificate or registration number.",
                                            d.supplier))
        for n in notes:
            if n["kind"] == "unreadable":
                # It may change prices or terms, so it holds the result until a readable copy replaces it.
                severity = "major" if n["replaced"] or n["supplier"] in decision.excluded else "critical"
                findings.append(Finding("unreadable_document", severity, "Document could not be read",
                                        f"{n['supplier']}: {n['document']} ({n['detail']}). Nothing from it is used. "
                                        "Upload a readable copy under the same file name.", n["supplier"]))
            elif n["kind"] == "ambiguous":
                findings.append(Finding("ambiguous_service", "major", "Ambiguous service description",
                                        f"{n['supplier']}: “{n['text'][:140]}”. {n['detail']}", n["supplier"]))
            elif n["kind"] == "reply_out_of_scope":
                findings.append(Finding("reply_out_of_scope", "major", "Reply went beyond the question",
                                        f"{n['supplier']}: {n['detail']}", n["supplier"]))
        passages = {}
        for d in docs:
            for x in d.spans or []:
                if not x.hidden:
                    passages.setdefault(d.supplier, []).append((d.name, x.text, d.version))
        findings += reread(lines, costs, passages)
        for f in findings:
            # A supplier already ruled out cannot be the winner, so its stray figures do not hold the result.
            if f.code in ("unused_figure", "unreadable_amount", "reservation") and f.supplier in decision.excluded:
                f.severity = "major"
        stated = {s: ", ".join(sorted(v)) for s, v in tax_basis.items()}
        # Only suppliers with a readable quote can be silent about tax. One yet to respond is not.
        quoted = {d.supplier for d in docs if d.spans is not None}
        silent = [s for s in suppliers if s in quoted and s not in stated]
        bases = set().union(*tax_basis.values())
        if stated and (silent or len(bases) > 1 or UNCLEAR_TAX in bases):
            eligible = [s for s in quoted if s not in decision.excluded]
            compared = set().union(*(tax_basis.get(s, set()) for s in eligible))
            # Mixed bases, or a basis stated by some and not others, mean the totals may not be comparable.
            unsafe = len(compared) > 1 or UNCLEAR_TAX in compared or (compared and any(s in silent for s in eligible))
            findings.append(Finding("tax_treatment_differs", "critical" if unsafe else "major",
                                    "Tax treatment is not stated consistently",
                                    "; ".join(f"{s}: {v}" for s, v in stated.items()) + (f"; not stated by {', '.join(silent)}" if silent else "")
                                    + ". Totals are compared as stated; confirm all prices use the same tax basis.", None))
        blocking = [f for f in findings if f.code in BLOCKING or f.severity == "critical"]
        if blocking and decision.state in ("verified_recommendation", "conditional_recommendation", "decision_sensitive"):
            decision.state = "human_review_required"
            decision.recommended = None
            decision.explanation = ("The independent challenge could not confirm the result: " + blocking[0].detail +
                                    f" ({len(blocking)} blocking finding{'s' if len(blocking) > 1 else ''}.)")
            decision.next_action = "Resolve the challenge findings, or ask the supplier, before any approval."
        challenger_span.set_attribute("decisionproof.findings_total", len(findings))
        challenger_span.set_attribute("decisionproof.findings_blocking", sum(1 for f in findings if f.severity in ("critical", "major")))
    with span("agent.clarification", "AGENT", event_id) as sp:
        questions = plan(costs, decision, [s for s, e in (eligibility or {}).items() if e == "unclear"])
        sp.set_attribute("decisionproof.questions", len(questions))
        sp.set_attribute("decisionproof.questions_that_can_change_winner", sum(1 for q in questions if q.get("ask")))
    return Analysis(lines, costs, decision, findings, questions, injections, notes, base=base)


import re  # noqa: E402

CERT = re.compile(r"\b(ISO ?27001|ISO ?9001|Cyber Essentials( Plus)?|SOC ?2|PCI[- ]DSS)\b", re.I)
CERT_EVIDENCE = re.compile(r"certificate (number|no\.?)|registration (number|no\.?)|\battached certificate\b", re.I)
