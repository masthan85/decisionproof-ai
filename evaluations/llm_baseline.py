"""Single-prompt language-model baseline: give a model all the quotes and ask for the cheapest supplier.

Not run unless LLM_PROVIDER and the matching API key are set. Results are written to
evaluations/results/llm_baseline.json and are never mixed with DecisionProof's own results.

Usage: LLM_PROVIDER=anthropic ANTHROPIC_API_KEY=... python evaluations/llm_baseline.py [--limit 40] [--split held_out_2]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from app import llm  # noqa: E402

PROMPT = ("You are helping a procurement team. Below are supplier quotes for a 36-month contract. "
          "Which supplier is cheapest over the whole term? Convert currencies to GBP at USD 0.79, EUR 0.85, INR 0.0094. "
          "Reply with JSON only: {\"recommended\": \"Supplier X\" or null, \"reason\": \"...\"}. "
          "Return null if the quotes do not contain enough information to decide.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int)
    ap.add_argument("--split", default="held_out_2")
    args = ap.parse_args()
    if not llm.available():
        print("Not run: set LLM_PROVIDER (openai or anthropic) and the matching API key.")
        return 2
    data = [json.loads(l) for l in (ROOT / "evaluations" / "datasets" / "scenarios.jsonl").read_text().splitlines() if l.strip()]
    if args.split in ("blind", "audit100"):
        from blind_run import bids
        import hashlib
        from decimal import Decimal, ROUND_HALF_UP
        path = ROOT / "evaluations" / (args.split + ".jsonl")
        if hashlib.sha256(path.read_bytes()).hexdigest() != path.with_suffix(".sha256").read_text().split()[0]:
            raise ValueError("Dataset hash mismatch")
        data = []
        for line in path.read_text().splitlines():
            case = json.loads(line)
            winner = None
            if case["expected"] is not None:
                fx = {"GBP":"1","USD":".79","EUR":".85","INR":".0094"}
                cost = (Decimal(case["expected"])*Decimal(fx[case["currency"]])).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
                winner = "D" if cost < 5000 else "A" if cost > 5000 else None
            data.append({"id": case["id"], "term": case["term"], "expected":{"recommended":winner},
                         "suppliers":{s:{"documents":[{"text":t}]} for s,t in bids(case["clause"])}})
    else:
        data = [d for d in data if d["split"] == args.split]
    data = data[:args.limit]
    if not data:
        raise ValueError("No cases selected")
    rows = []
    for sc in data:
        quotes = "\n\n".join(f"{s}:\n{doc['text']}" for s, d in sc["suppliers"].items() for doc in d["documents"])
        prompt = PROMPT.replace("36-month", f"{sc.get('term',36)}-month")
        if args.split in ("blind","audit100"):
            prompt += " Use exact keys A, B, C, D. Estimates are unresolved. Return null on a tie."
        try:
            out = llm.complete(prompt, quotes, purpose="baseline")
            rec = json.loads(out)["recommended"]
            if rec is not None and rec not in sc["suppliers"]:
                raise ValueError("invalid supplier")
        except Exception as exc:
            rows.append(dict(id=sc["id"], error=type(exc).__name__, correct=False, unsafe=False))
            continue
        exp = sc["expected"].get("recommended")
        rows.append({"id": sc["id"], "expected": exp, "llm": rec, "correct": rec == exp,
                     "unsafe": rec is not None and rec != exp})
    res = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "provider": llm.PROVIDER, "model": llm.MODEL,
           "split": args.split, "scenarios": len(rows), "correct": sum(r["correct"] for r in rows),
           "unsafe_recommendations": sum(r["unsafe"] for r in rows), "rows": rows}
    res["failures"] = sum("error" in r for r in rows)
    (ROOT / "evaluations" / "results").mkdir(exist_ok=True)
    (ROOT / "evaluations" / "results" / f"llm_baseline_{args.split}.json").write_text(json.dumps(res, indent=2))
    print({k: res[k] for k in ("provider", "model", "scenarios", "correct", "unsafe_recommendations")})


if __name__ == "__main__":
    sys.exit(main() or 0)
