"""Decision analysis: who wins, whether the evidence supports it, and what would change it.

Nothing here is specific to any demo supplier. Thresholds are derived from the data.
"""
from __future__ import annotations

from itertools import combinations
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from financial_engine.money import fmt, q
from financial_engine.normalise import SupplierCost
from evidence_engine.types import CATEGORY_LABEL

STATES = {
    "verified_recommendation": "Verified recommendation",
    "conditional_recommendation": "Conditional recommendation",
    "decision_sensitive": "Decision sensitive",
    "insufficient_evidence": "Insufficient evidence",
    "conflicting_evidence": "Conflicting evidence",
    "human_review_required": "Human review required",
    "no_eligible_supplier": "No eligible supplier",
    "approved": "Approved",
    "rejected": "Rejected",
}


@dataclass
class Threshold:
    supplier: str
    categories: list[str]
    value: Decimal | None          # sum of the unknown/uncertain costs at which the outcome changes
    rival: str | None
    can_change_winner: bool
    kind: str                       # unknown | estimate
    explanation: str
    rival_uncertain: bool = False

    def to_dict(self):
        return {"supplier": self.supplier, "categories": self.categories,
                "labels": [CATEGORY_LABEL.get(c, c) for c in self.categories],
                "value": None if self.value is None else str(q(self.value)),
                "display": fmt(self.value) if self.value is not None else None, "rival": self.rival,
                "can_change_winner": self.can_change_winner, "kind": self.kind, "explanation": self.explanation,
                "rival_uncertain": self.rival_uncertain}


@dataclass
class Decision:
    state: str
    recommended: str | None
    leader: str | None
    ranking: list[dict]
    thresholds: list[Threshold]
    headline_findings: list[str]
    explanation: str
    next_action: str
    eligible: list[str]
    excluded: dict[str, str] = field(default_factory=dict)
    weight_stability: dict | None = None

    def to_dict(self):
        return {"state": self.state, "state_label": STATES[self.state], "recommended": self.recommended,
                "leader": self.leader, "ranking": self.ranking, "thresholds": [t.to_dict() for t in self.thresholds],
                "headline_findings": self.headline_findings, "explanation": self.explanation,
                "next_action": self.next_action, "eligible": self.eligible, "excluded": self.excluded,
                "weight_stability": self.weight_stability}


def _interval(sc: SupplierCost) -> tuple[Decimal, Decimal | None]:
    return sc.known_total, (sc.known_total if sc.complete else None)


SCORE_MAX = Decimal(10)
AWARDABLE = ("verified_recommendation", "conditional_recommendation", "decision_sensitive")


def score_problems(scores) -> list[str]:
    """Scores must be numbers from 0 to 10, held as {supplier: {criterion: score}}."""
    if not isinstance(scores, dict) or not all(isinstance(v, dict) for v in scores.values()):
        return ["Scores must be listed by supplier and then by criterion"]
    out = []
    for supplier, by_criterion in scores.items():
        for criterion, value in by_criterion.items():
            try:
                n = Decimal(str(value))
                valid = n.is_finite() and 0 <= n <= SCORE_MAX
            except InvalidOperation:
                valid = False
            if not valid:
                out.append(f"{supplier}'s {criterion.replace('_', ' ')} score must be from 0 to {SCORE_MAX}")
    return out


def analyse(costs: dict[str, SupplierCost], eligibility: dict[str, str] | None = None,
            mode: str = "cost", weights: dict[str, Decimal] | None = None,
            scores: dict[str, dict[str, Decimal]] | None = None) -> Decision:
    decision = _decide(costs, eligibility, mode, weights, scores)
    winner = decision.recommended
    if winner and decision.state in AWARDABLE and (eligibility or {}).get(winner) == "unclear":
        decision.state, decision.recommended = "human_review_required", None
        decision.explanation = f"{winner} ranks first, but whether it meets the mandatory requirements is unclear."
        decision.next_action = f"Confirm {winner}'s eligibility before any approval."
    return decision


def _decide(costs: dict[str, SupplierCost], eligibility: dict[str, str] | None = None,
            mode: str = "cost", weights: dict[str, Decimal] | None = None,
            scores: dict[str, dict[str, Decimal]] | None = None) -> Decision:
    eligibility = eligibility or {}
    excluded = {s: "Fails a mandatory requirement" for s, e in eligibility.items() if e == "ineligible" and s in costs}
    eligible = [s for s in costs if s not in excluded]
    if not eligible:
        return Decision("no_eligible_supplier", None, None, [], [], [],
                        "No supplier meets every mandatory requirement.", "Review requirements or invite more suppliers.",
                        [], excluded)
    if mode == "weighted" and weights:
        return _analyse_weighted(costs, eligible, excluded, weights, scores or {})

    # ---- cost-only analysis over intervals ----
    iv = {s: _interval(costs[s]) for s in eligible}
    contradictory = {s: [c for c, comp in costs[s].components.items() if comp.kind == "contradictory"] for s in eligible}
    ranking = sorted(eligible, key=lambda s: (iv[s][0], iv[s][1] is None, s))
    rank_rows = [{"supplier": s, "known_total": str(q(iv[s][0])), "display": fmt(iv[s][0]) + ("" if iv[s][1] is not None else " + unknown"),
                  "complete": iv[s][1] is not None, "unknowns": costs[s].unknowns,
                  "headline": None if costs[s].headline is None else str(q(costs[s].headline))} for s in ranking]

    complete = [s for s in eligible if iv[s][1] is not None]
    best_complete = min(complete, key=lambda s: iv[s][0]) if complete else None

    thresholds: list[Threshold] = []
    for s in eligible:
        sc = costs[s]
        if sc.complete:
            continue
        rivals = [r for r in eligible if r != s]
        if not rivals:
            continue
        # Compare against the cheapest supplier whose total is complete: only then is "beats ... only if"
        # a true statement. With no complete rival, fall back to known costs and say so.
        complete_rivals = [r for r in rivals if iv[r][1] is not None]
        rival_uncertain = not complete_rivals
        rival = min(complete_rivals or rivals, key=lambda r: iv[r][0])
        r_val = iv[rival][0]
        gap = r_val - sc.known_total
        cats = sc.unknowns
        label = " and ".join(CATEGORY_LABEL.get(c, c).lower() for c in cats)
        noun = "cost is" if len(cats) == 1 else "costs together are"
        if gap > 0 and not rival_uncertain:
            expl = (f"{s} beats {rival} only if its {label} {noun} under {fmt(gap)}. "
                    f"At exactly {fmt(gap)} they tie; above it {rival} wins on cost.")
            thresholds.append(Threshold(s, cats, gap, rival, True, "unknown", expl, False))
        elif gap > 0:
            expl = (f"{s} stays below {rival}'s known costs only if its {label} {noun} under {fmt(gap)}. "
                    f"{rival}'s total is also incomplete, so no supplier can be ranked on cost yet.")
            thresholds.append(Threshold(s, cats, gap, rival, True, "unknown", expl, True))
        elif gap == 0 and not rival_uncertain:
            expl = (f"{s} would tie with {rival} if its {label} came to nothing, and loses to it otherwise. "
                    f"Confirm the figure before relying on {rival}.")
            thresholds.append(Threshold(s, cats, Decimal(0), rival, True, "unknown", expl, False))
        elif not rival_uncertain:
            expl = (f"Even at zero, {s}'s {label} cannot bring it below {rival} ({fmt(sc.known_total)} already exceeds "
                    f"{fmt(r_val)}). This gap cannot change the winner.")
            thresholds.append(Threshold(s, cats, None, rival, False, "unknown", expl, False))
        else:
            expl = (f"{s} already costs more than {rival}'s known costs, but {rival}'s total is incomplete too, "
                    f"so {s} cannot yet be ruled out.")
            thresholds.append(Threshold(s, cats, None, rival, True, "unknown", expl, True))

    critical = [t for t in thresholds if t.can_change_winner]
    leader = ranking[0]
    headline = _headline_findings(costs, eligible, iv)

    # estimates: could a plausible change to an estimated figure change the winner?
    if best_complete and not critical:
        others = [s for s in eligible if s != best_complete]
        for s in eligible:
            for cat, comp in costs[s].components.items():
                if comp.kind != "estimated" or comp.term_amount is None:
                    continue
                if s == best_complete and others:
                    runner = min(others, key=lambda r: iv[r][0])
                    swing = iv[runner][0] - iv[s][0]
                    thresholds.append(Threshold(s, [cat], comp.term_amount + swing, runner, True, "estimate",
                                                f"{s} stays ahead unless its estimated {CATEGORY_LABEL[cat].lower()} rises above "
                                                f"{fmt(comp.term_amount + swing)} (now {fmt(comp.term_amount)})."))
                elif s != best_complete:
                    need = iv[s][0] - iv[best_complete][0]
                    can = need < comp.term_amount
                    thresholds.append(Threshold(s, [cat], comp.term_amount - need if can else None, best_complete, can, "estimate",
                                                (f"{s} would overtake {best_complete} if its estimated {CATEGORY_LABEL[cat].lower()} fell below "
                                                 f"{fmt(comp.term_amount - need)}." if can else
                                                 f"Even at zero, {s}'s estimated {CATEGORY_LABEL[cat].lower()} ({fmt(comp.term_amount)}) "
                                                 f"cannot close the {fmt(need)} gap to {best_complete}.")))

    # ---- state ----
    if any(contradictory[s] for s in eligible if s in (leader, best_complete)):
        s = next(s for s in eligible if contradictory[s] and s in (leader, best_complete))
        return Decision("conflicting_evidence", None, leader, rank_rows, thresholds, headline,
                        f"{s} gives conflicting figures for {', '.join(CATEGORY_LABEL[c].lower() for c in contradictory[s])}. "
                        "No recommendation until the conflict is resolved.",
                        f"Ask {s} which figure is correct.", eligible, excluded)
    if critical:
        t = sorted(critical, key=lambda t: (t.value is None, t.value or 0))[0]
        return Decision("insufficient_evidence", None, leader, rank_rows, thresholds, headline,
                        "No winner can be justified yet. " + t.explanation,
                        f"Ask {t.supplier} for its {' and '.join(CATEGORY_LABEL[c].lower() for c in t.categories)} cost.",
                        eligible, excluded)
    if best_complete is None:
        return Decision("insufficient_evidence", None, leader, rank_rows, thresholds, headline,
                        "No supplier has a complete, cited total.", "Ask suppliers for the missing figures.", eligible, excluded)
    tied = [s for s in complete if iv[s][0] == iv[best_complete][0]]
    if len(tied) > 1:
        return Decision("human_review_required", None, best_complete, rank_rows, thresholds, headline,
                        f"{' and '.join(tied)} tie at {fmt(iv[best_complete][0])}. Cost cannot separate them.",
                        "Decide on non-cost grounds; your reason will be recorded.", eligible, excluded)
    est_flip = [t for t in thresholds if t.kind == "estimate" and t.can_change_winner and t.supplier != best_complete]
    runner = sorted([s for s in eligible if s != best_complete], key=lambda s: iv[s][0])
    margin = (iv[runner[0]][0] - iv[best_complete][0]) if runner else None
    expl = f"{best_complete} has the lowest complete, cited total at {fmt(iv[best_complete][0])}"
    if margin is not None:
        expl += f", {fmt(margin)} below {runner[0]}"
    expl += "."
    if est_flip:
        return Decision("decision_sensitive", best_complete, best_complete, rank_rows, thresholds, headline,
                        expl + " " + est_flip[0].explanation, f"Confirm {est_flip[0].supplier}'s estimated figure before awarding.",
                        eligible, excluded)
    if costs[best_complete].assumptions:
        return Decision("conditional_recommendation", best_complete, best_complete, rank_rows, thresholds, headline,
                        expl + " It rests on: " + " ".join(costs[best_complete].assumptions),
                        "Approve with the stated conditions, or confirm them first.", eligible, excluded)
    return Decision("verified_recommendation", best_complete, best_complete, rank_rows, thresholds, headline,
                    expl + " Every figure in its total is cited and no open gap can change the result.",
                    "Approve the award, or override with a recorded reason.", eligible, excluded)


def _headline_findings(costs, eligible, iv) -> list[str]:
    out = []
    for a in eligible:
        for b in eligible:
            if a == b:
                continue
            ha, hb = costs[a].headline, costs[b].headline
            if ha is None or hb is None:
                continue
            # a looks cheaper than b on headline price but costs more in total (both totals complete)
            if ha < hb and iv[a][1] is not None and iv[b][1] is not None and iv[a][0] > iv[b][0]:
                out.append(f"{a} appears {fmt(hb - ha)} cheaper than {b} on its headline licence price, "
                           f"but costs {fmt(iv[a][0] - iv[b][0])} more once every cost is counted.")
    return out


# ---------------- weighted multi-criteria ----------------

def _weighted_scores(costs, eligible, weights, scores, override: dict[str, Decimal] | None = None):
    override = override or {}
    totals = {s: costs[s].known_total + override.get(s, Decimal(0)) for s in eligible}
    lo = min(totals.values())
    res = {}
    for s in eligible:
        cost_score = Decimal(10) * lo / totals[s] if totals[s] > 0 else Decimal(10)
        total = Decimal(str(weights.get("cost", 0))) * cost_score
        for crit, w in weights.items():
            if crit == "cost":
                continue
            total += Decimal(str(w)) * Decimal(str(scores.get(s, {}).get(crit, 0)))
        res[s] = total
    return res


UNBOUNDED = Decimal("1e12")  # stands for "any amount, however large"


def _flag_indirect_reversal(costs, eligible, weights, scores, leader, thresholds) -> None:
    """Cost scores are relative to the cheapest total, so a supplier that cannot win can still reorder the others.

    The gap between a rival and the leader moves one way in the rival's unknown amount, in the leader's, and in
    the cheapest total, which the remaining suppliers can only raise. So each rival needs eight cases at most:
    its amount, the leader's and everyone else's, each at "nothing" or "unbounded". No combinations are searched.
    """
    incomplete = [s for s in eligible if not costs[s].complete]

    def overtaking(group):
        sc = _weighted_scores(costs, eligible, weights, scores, dict.fromkeys(group, UNBOUNDED))
        return next((r for r in eligible if r != leader and sc[r] >= sc[leader]), None)

    for rival in (r for r in eligible if r != leader):
        others = [s for s in incomplete if s not in (rival, leader)]
        pair = [s for s in (rival, leader) if s in incomplete]
        for own in ([], pair[:1], pair[1:], pair):
            for rest in ([], others):
                group = [*own, *rest]
                if not group or not overtaking(group):
                    continue
                for s in list(group):  # name only the suppliers whose amounts are needed
                    smaller = [g for g in group if g != s]
                    if smaller and overtaking(smaller):
                        group = smaller
                first = min(group, key=eligible.index)
                for t in thresholds:
                    if t.supplier == first:
                        t.can_change_winner, t.rival = True, None
                        t.explanation = (f"{t.supplier} need not win for its missing costs to matter: they change how "
                                         f"cost is scored for every supplier, and {overtaking(group)} could then rank "
                                         f"at or above {leader}.")
                return


def _analyse_weighted(costs, eligible, excluded, weights, scores) -> Decision:
    weights = {k: Decimal(str(v)) for k, v in weights.items()}
    problems = score_problems(scores)
    if problems:
        return Decision("human_review_required", None, None, [], [], [], " ".join(p + "." for p in problems),
                        "Correct the scores, then analyse again.", eligible, excluded)
    scores = {s: {k: Decimal(str(v)) for k, v in d.items()} for s, d in (scores or {}).items()}
    wsum = sum(weights.values())
    weights = {k: v / wsum for k, v in weights.items()}
    base = _weighted_scores(costs, eligible, weights, scores)
    ranking = sorted(eligible, key=lambda s: -base[s])
    rows = [{"supplier": s, "score": str(q(base[s])), "known_total": str(q(costs[s].known_total)),
             "complete": costs[s].complete, "unknowns": costs[s].unknowns} for s in ranking]
    leader = ranking[0]
    # A missing score is unknown, not zero. A winner stands only if no value from 0 to 10 could change it.
    missing = [(s, c) for s in eligible for c, w in weights.items()
               if c != "cost" and w > 0 and c not in scores.get(s, {})]
    if missing:
        best_case = {s: base[s] + sum(weights[c] * SCORE_MAX for m, c in missing if m == s) for s in eligible}
        settled = all(costs[s].complete for s in eligible) and all(base[leader] > best_case[s] for s in eligible if s != leader)
        if not settled:
            names = "; ".join(f"{s}: {c.replace('_', ' ')}" for s, c in missing)
            return Decision("insufficient_evidence", None, leader, rows, [], [],
                            f"Scores are missing and could change the result ({names}).",
                            "Record the missing scores, then analyse again.", eligible, excluded)
    thresholds = []
    for s in eligible:
        if costs[s].complete:
            continue
        # bisection on the unknown amount: largest value at which s still leads
        def leads(x: Decimal) -> bool:
            sc = _weighted_scores(costs, eligible, weights, scores, {s: x})
            return all(sc[s] > sc[r] for r in eligible if r != s)
        if not leads(Decimal(0)):
            thresholds.append(Threshold(s, costs[s].unknowns, None, leader, False, "unknown",
                                        f"Even at zero, {s}'s missing costs would not make it the top-scoring supplier."))
            continue
        lo_v, hi_v = Decimal(0), max(costs[r].known_total for r in eligible) * 2
        for _ in range(80):
            mid = (lo_v + hi_v) / 2
            if leads(mid):
                lo_v = mid
            else:
                hi_v = mid
        thresholds.append(Threshold(s, costs[s].unknowns, q(hi_v), None, True, "unknown",
                                    f"{s} stays top-scoring only if its missing costs total under about {fmt(q(hi_v))}."))
    if not any(t.can_change_winner for t in thresholds):
        _flag_indirect_reversal(costs, eligible, weights, scores, leader, thresholds)
    stability = _cost_weight_stability(costs, eligible, weights, scores, leader)
    critical = [t for t in thresholds if t.can_change_winner]
    if critical:
        return Decision("insufficient_evidence", None, leader, rows, thresholds, [], critical[0].explanation,
                        f"Ask {critical[0].supplier} for its missing costs.", eligible, excluded, stability)
    tied = [s for s in eligible if q(base[s]) == q(base[leader])]
    if len(tied) > 1:
        return Decision("human_review_required", None, leader, rows, thresholds, [],
                        f"{' and '.join(tied)} tie on a weighted score of {q(base[leader])}.",
                        "Decide on other grounds; your reason will be recorded.", eligible, excluded, stability)
    state = "decision_sensitive" if stability and stability.get("narrow") else "verified_recommendation"
    if state == "verified_recommendation" and costs[leader].assumptions:
        state = "conditional_recommendation"  # same rule as cost mode: estimates and conversions are assumptions
    return Decision(state, leader, leader, rows, thresholds, [],
                    f"{leader} has the highest weighted score ({q(base[leader])} of 10).",
                    "Approve the award, or override with a recorded reason.", eligible, excluded, stability)


def _cost_weight_stability(costs, eligible, weights, scores, leader):
    if "cost" not in weights or len(eligible) < 2:
        return None
    others = {k: v for k, v in weights.items() if k != "cost"}
    osum = sum(others.values()) or Decimal(1)
    holds = []
    for i in range(0, 101):
        wc = Decimal(i) / 100
        w = {"cost": wc, **{k: (Decimal(1) - wc) * v / osum for k, v in others.items()}}
        sc = _weighted_scores(costs, eligible, w, scores)
        holds.append(max(sc, key=sc.get) == leader)
    cur = int(q(weights["cost"] * 100))
    lo = cur
    while lo > 0 and holds[lo - 1]:
        lo -= 1
    hi = cur
    while hi < 100 and holds[hi + 1]:
        hi += 1
    return {"current_cost_weight": cur, "holds_from": lo, "holds_to": hi, "narrow": (hi - lo) < 20,
            "explanation": f"{leader} stays first while the cost weight is between {lo}% and {hi}% (now {cur}%)."}
