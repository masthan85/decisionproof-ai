"""The indirect-reversal check must stay fast and agree with trying every combination."""
import random
import signal
import time
from decimal import Decimal
from itertools import combinations
from types import SimpleNamespace

from decision_engine import decision as d

WEIGHTS = {"cost": Decimal("0.6"), "quality": Decimal("0.4")}


def case(rng, n, incomplete):
    names = [f"S{i}" for i in range(n)]
    costs = {s: SimpleNamespace(known_total=Decimal(rng.choice([0, 50, 100, 101, 150, 400, 900])),
                                complete=i not in incomplete, unknowns=["support"])
             for i, s in enumerate(names)}
    scores = {s: {"quality": Decimal(rng.randint(0, 10))} for s in names}
    return names, costs, scores


def flagged(names, costs, scores, leader):
    thresholds = [d.Threshold(s, ["support"], None, leader, False, "unknown", "") for s in names if not costs[s].complete]
    d._flag_indirect_reversal(costs, names, WEIGHTS, scores, leader, thresholds)
    return [t for t in thresholds if t.can_change_winner]


def brute_force(names, costs, scores, leader):
    incomplete = [s for s in names if not costs[s].complete]
    for size in range(1, len(incomplete) + 1):
        for group in combinations(incomplete, size):
            sc = d._weighted_scores(costs, names, WEIGHTS, scores, dict.fromkeys(group, d.UNBOUNDED))
            if any(r != leader and sc[r] >= sc[leader] for r in names):
                return True
    return False


def test_agrees_with_trying_every_combination():
    rng = random.Random(7)
    seen = set()
    for _ in range(1500):
        n = rng.randint(2, 6)
        names, costs, scores = case(rng, n, set(rng.sample(range(n), rng.randint(1, n))))
        base = d._weighted_scores(costs, names, WEIGHTS, scores)
        leader = max(names, key=lambda s: base[s])
        expected = brute_force(names, costs, scores, leader)
        seen.add(expected)
        assert bool(flagged(names, costs, scores, leader)) is expected, (costs, scores, leader)
    assert seen == {True, False}


def test_many_incomplete_suppliers_are_checked_quickly():
    names = [f"S{i}" for i in range(40)]
    costs = {s: SimpleNamespace(known_total=Decimal(100), complete=s == "S0", unknowns=["support"]) for s in names}
    scores = {s: {"quality": Decimal(10 if s == "S0" else 0)} for s in names}  # nobody can catch the leader
    def too_slow(*_):
        raise TimeoutError("the check did not finish")

    signal.signal(signal.SIGALRM, too_slow)
    signal.alarm(10)
    start = time.perf_counter()
    try:
        assert flagged(names, costs, scores, "S0") == []
    finally:
        signal.alarm(0)
    assert time.perf_counter() - start < 2
