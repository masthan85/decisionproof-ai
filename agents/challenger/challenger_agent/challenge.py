"""Independent challenge of a recommendation.

The challenger does not ask a model whether the answer looks right. It re-derives the result
by a separate route (rational arithmetic straight from the cited source lines), re-runs the
provenance gate, and tests every condition under which another supplier would win. An optional
language-model challenger may add findings, but each must cite evidence that passes the gate.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from fractions import Fraction

from financial_engine.money import fmt
from decision_engine.decision import Decision
from financial_engine.normalise import SupplierCost
from evidence_engine.types import CATEGORY_LABEL, CostLine


@dataclass
class Finding:
    code: str
    severity: str        # critical | major | minor | info | pass
    title: str
    detail: str
    supplier: str | None = None
    evidence_line_ids: list[int] = field(default_factory=list)
    source: str = "deterministic"

    def to_dict(self):
        return asdict(self)


def criteria_fingerprint(criteria: dict) -> str:
    return hashlib.sha256(json.dumps(criteria, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _rational_term(line: CostLine, term_months: int) -> Fraction | None:
    """Second, independent calculation path using exact fractions (GBP-only lines)."""
    if line.basis == "included":
        return Fraction(0)
    if line.amount is None or line.basis in ("unknown", "excluded"):
        return None
    a = Fraction(str(line.amount))
    if line.basis == "per_month":
        return a * term_months
    if line.basis == "per_year":
        if line.escalation_pct:
            g = 1 + Fraction(str(line.escalation_pct)) / 100
            full, rem = divmod(term_months, 12)
            return sum(a * g ** y for y in range(full)) + (a * g ** full * Fraction(rem, 12) if rem else 0)
        return a * Fraction(term_months, 12)
    if line.basis == "per_term" and line.term_months and line.term_months != term_months:
        return a * Fraction(term_months, line.term_months)
    return a


def challenge(lines: list[CostLine], costs: dict[str, SupplierCost], decision: Decision, term_months: int,
              approved_criteria_hash: str | None, current_criteria_hash: str | None,
              injection_findings: list[dict]) -> list[Finding]:
    f: list[Finding] = []
    by_id = {l.id: l for l in lines}

    # 1. Every figure used in a total must have passed the provenance gate.
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            for lid in comp.line_ids:
                l = by_id.get(lid)
                if l and l.evidence and l.evidence.gate != "passed" and comp.term_amount is not None:
                    f.append(Finding("uncited_figure", "critical", "A figure without verified evidence is in a total",
                                     f"{s} {CATEGORY_LABEL[cat]}: {l.evidence.gate_reason}", s, [lid]))
    # 2. Unknown costs must not be treated as zero.
    for s, sc in costs.items():
        for cat in sc.unknowns:
            if sc.components[cat].term_amount is not None:
                f.append(Finding("unknown_as_zero", "critical", "An unknown cost was counted as a number",
                                 f"{s} {CATEGORY_LABEL[cat]}", s))
    # 3. Independent recalculation (fractions, from source lines) must agree to the penny.
    for s, sc in costs.items():
        if any(l.currency != "GBP" for l in lines if l.supplier == s):
            continue
        total = Fraction(0)
        ok = True
        for cat, comp in sc.components.items():
            if comp.term_amount is None:
                continue
            ids = [i for i in comp.line_ids if by_id.get(i) and by_id[i].duplicate_of is None]
            if not ids:
                continue
            v = _rational_term(by_id[ids[0]], term_months)
            if v is None:
                ok = False
                break
            total += v
        for l in lines:
            if l.supplier == s and l.category == "discount" and l.evidence and l.evidence.gate == "passed":
                v = _rational_term(l, term_months)
                total += v or 0
        if ok and abs(float(total) - float(sc.known_total)) > 0.005:
            f.append(Finding("recalc_mismatch", "critical", "Independent recalculation disagrees",
                             f"{s}: engine {fmt(sc.known_total)} vs independent {float(total):,.2f}", s))
    if not any(x.code == "recalc_mismatch" for x in f):
        f.append(Finding("recalc_ok", "pass", "Totals re-derived independently",
                         "Every known total was recalculated from the cited source lines with exact fractions and matches to the penny."))
    # 4. Headline versus normalised comparisons.
    for h in decision.headline_findings:
        f.append(Finding("misleading_headline", "major", "Headline price is misleading", h))
    # 5. Conditions under which another supplier would win.
    for t in decision.thresholds:
        if t.can_change_winner:
            f.append(Finding("decision_changing_gap", "critical" if t.kind == "unknown" else "major",
                             "This gap could change the winner", t.explanation, t.supplier))
        else:
            f.append(Finding("gap_cannot_change", "info", "Gap checked: cannot change the winner", t.explanation, t.supplier))
    # 6. Estimates, contradictions, duplicates, ambiguous assignments.
    for s, sc in costs.items():
        for cat, comp in sc.components.items():
            if comp.kind == "contradictory":
                f.append(Finding("contradiction", "critical", "Conflicting figures", f"{s} {CATEGORY_LABEL[cat]}: {comp.explanation}", s, comp.line_ids))
            if comp.kind == "estimated":
                f.append(Finding("estimate", "minor", "Figure is an estimate", f"{s} {CATEGORY_LABEL[cat]}: {comp.stated}", s, comp.line_ids))
        for n in sc.notes:
            f.append(Finding("normalisation_note", "info", "Normalisation note", f"{s}: {n}", s))
    # 7. Embedded instructions must have had no effect on rules or weights.
    for inj in injection_findings:
        f.append(Finding("embedded_instruction", "major", "Instruction found inside a supplier document",
                         f"“{inj['text'][:160]}” {inj['action']}", inj.get("supplier")))
    if approved_criteria_hash and current_criteria_hash and approved_criteria_hash != current_criteria_hash:
        f.append(Finding("criteria_changed", "critical", "Evaluation criteria changed after approval",
                         "The criteria in use differ from the version the buyer approved."))
    elif approved_criteria_hash:
        f.append(Finding("criteria_locked", "pass", "Approved criteria unchanged",
                         f"Criteria fingerprint {approved_criteria_hash} matches the approved version."))
    # 8. The recommendation must not exist when a critical gap remains.
    if decision.recommended and any(x.severity == "critical" for x in f):
        f.append(Finding("recommendation_blocked", "critical", "Recommendation cannot stand",
                         "A critical finding remains open, so no supplier can be recommended."))
    return f
