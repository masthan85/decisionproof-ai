"""Run only synthetic fixtures, with no external services. Output includes failures."""
import csv
import json
import math
import os
import statistics
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from commercial_score import evaluate
from persona_lab import CASES, ROOT

EXTRA = ["£3,000 per database", "£3,000 for each location", "£3,000 per 100 records",
         "£3,000 per consultant day", "between £3,000 and £9,000", "minimum £3,000",
         "£3,000 if signed by 31 December", "£3,000 for the first year only"]


def pence(value):
    scaled = value * 100
    if scaled != int(scaled):
        raise ValueError("Fractional penny")
    return int(scaled)


def main():
    from decimal import Decimal
    for key in ("FI_API_KEY", "FI_SECRET_KEY"):
        os.environ.pop(key, None)
    os.environ.update(LLM_PROVIDER="none", DATABASE_URL="sqlite:///:memory:")
    sys.path[:0] = [str(ROOT/"apps/api"), str(ROOT/"tests/python")] + [
        str(p) for d in ("agents", "packages") for p in (ROOT/d).iterdir() if p.is_dir()]
    from test_rate_review import demo
    from app import db, tracing
    db.init_db()
    rows = []
    archived = {}
    for line in (ROOT/"evaluations/review/mixed_before.txt").read_text(encoding="utf-8").splitlines():
        phrase, price, state, supplier, letter = line.rsplit(" ", 4)
        archived[phrase] = dict(known_pence=pence(Decimal(price)), state=state,
                                winner=supplier + " " + letter)
    for clause, total, winner, missing in CASES + [(x, "145000", None, True) for x in EXTRA]:
        target = dict(known_pence=pence(Decimal(total)),
                      migration_pence=None if missing else pence(Decimal(total)-Decimal("145000")),
                      winner=winner, ask_migration=missing,
                      state="insufficient_evidence" if missing else
                      "verified_recommendation" if winner else "human_review_required")
        for channel in (["quote", "reply"] if clause else ["quote"]):
            start = time.perf_counter()
            error = None
            actual = None
            try:
                result = demo(clause, reply=channel == "reply")
                d = result.costs["Supplier D"]
                amount = d.components["migration"].term_amount
                actual = dict(known_pence=pence(d.known_total),
                              migration_pence=None if amount is None else pence(amount),
                              winner=result.decision.recommended, state=result.decision.state,
                              ask_migration=any(q["ask"] and q["supplier"] == "Supplier D"
                                                and "migration" in q["categories"] for q in result.questions))
            except Exception as exc:
                error = type(exc).__name__
            elapsed = round(1000 * (time.perf_counter()-start), 2)
            tracing.flush()
            label = channel + " | " + (clause or "Migration unpriced")
            before = archived.get(clause) if channel == "quote" else None
            rows.append(dict(input=label, output=actual, expected=target, error=error, ms=elapsed, before=before,
                             **evaluate(label, actual, target)))
    times = sorted(r["ms"] for r in rows)
    report = dict(generated_at=datetime.now(timezone.utc).isoformat(), rows=rows,
                  median=round(statistics.median(times), 2), p95=times[math.ceil(.95*len(times))-1],
                  passed=sum(int(r["score"]) for r in rows),
                  crashes=sum(bool(r["error"]) for r in rows),
                  unsafe=sum(bool(r["output"] and r["output"]["state"] == "verified_recommendation"
                                  and not r["score"]) for r in rows))
    folder = ROOT/"evaluations/results"
    folder.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=folder, delete=False, encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    os.replace(f.name, folder/"commercial.json")
    with (folder/"commercial.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["input", "output", "expected"])
        for r in rows:
            writer.writerow([r["input"], json.dumps(r["output"]), json.dumps(r["expected"])])
            if not r["score"]:
                print(r["input"], r["error"] or r["reason"])
    print(report["passed"], "of", len(rows), "passed.", report["crashes"], "crashes.")
    return int(report["passed"] != len(rows))


if __name__ == "__main__":
    sys.exit(main())
