"""The frozen comparison set must stay byte-for-byte what was committed before the agent was built."""
import hashlib
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path

FROZEN = Path(__file__).resolve().parents[2] / "evaluations" / "frozen"


def _cases():
    return [json.loads(l) for l in (FROZEN / "cases.jsonl").read_bytes().decode("utf-8").splitlines() if l.strip()]


def test_frozen_set_is_unchanged_and_balanced():
    raw = (FROZEN / "cases.jsonl").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == (FROZEN / "cases.sha256").read_text().split()[0]
    cases = _cases()
    assert len(cases) == 60 and len({c["id"] for c in cases}) == 60
    tags = Counter(c["tags"][0] for c in cases)
    assert set(tags.values()) == {10} and len(tags) == 6
    for c in cases:
        assert len(c["suppliers"]) == 4
        assert set(c["truth"]) == set(c["suppliers"])


def test_each_winner_label_follows_from_its_totals():
    """A winner is named only when it is complete and strictly below every rival's complete or floor total."""
    for c in _cases():
        complete = {s: Decimal(t["known_total"]) for s, t in c["truth"].items() if t["complete"]}
        winner = None
        for s, total in complete.items():
            if all(Decimal(t["known_total"]) > total for o, t in c["truth"].items() if o != s):
                winner = s
        assert c["expected"]["recommended"] == winner, c["id"]
