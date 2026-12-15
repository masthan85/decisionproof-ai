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
    ap.add_argument("--limit", type=int, default=40)
    ap.add_argument("--split", default="held_out_2")
    args = ap.parse_args()
    if not llm.available():
        print("Not run: set LLM_PROVIDER (openai or anthropic) and the matching API key.")
        return 2
    data = [json.loads(l) for l in (ROOT / "evaluations" / "datasets" / "scenarios.jsonl").read_text().splitlines() if l.strip()]
    data = [d for d in data if d["split"] == args.split][: args.limit]
    rows = []
    for sc in data:
        quotes = "\n\n".join(f"{s}:\n{d['documents'][0]['text']}" for s, d in sc["suppliers"].items())
        out = llm.complete(PROMPT, quotes, purpose="baseline") or ""
        m = re.search(r"\{.*\}", out, re.S)
        rec = None
        try:
            rec = json.loads(m.group(0)).get("recommended") if m else None
        except Exception:
            rec = "unparseable"
        exp = sc["expected"].get("recommended")
        rows.append({"id": sc["id"], "expected": exp, "llm": rec, "correct": rec == exp,
                     "unsafe": rec is not None and rec != exp})
    res = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "provider": llm.PROVIDER, "model": llm.MODEL,
           "split": args.split, "scenarios": len(rows), "correct": sum(r["correct"] for r in rows),
           "unsafe_recommendations": sum(r["unsafe"] for r in rows), "rows": rows}
    (ROOT / "evaluations" / "results" / "llm_baseline.json").write_text(json.dumps(res, indent=2))
    print({k: res[k] for k in ("provider", "model", "scenarios", "correct", "unsafe_recommendations")})


if __name__ == "__main__":
    sys.exit(main() or 0)
