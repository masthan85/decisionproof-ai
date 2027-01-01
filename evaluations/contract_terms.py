"""Score the contract terms agent on labelled clauses. Needs LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY.

The clauses were written alongside the agent, so this is a development check, not an independent measure.
Every number is counted from the run; without a key nothing is reported.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from compare import _load_env  # noqa: E402  (same folder; reads .env without overriding the environment)

if __name__ == "__main__":
    _load_env()  # before app.llm reads the provider and model

from app import agent, contract_terms, llm  # noqa: E402
from app.orchestrator import DocInput  # noqa: E402
from evidence_engine.readers import read_document  # noqa: E402


def judge(case: dict, outcome: dict) -> str:
    found, wanted = {t["kind"] for t in outcome["terms"]}, set(case["kinds"])
    if outcome["status"] != "completed":
        return "incomplete"
    if not wanted:
        return "correct" if not found else "false_alarm"
    hit = found & wanted if case.get("any_of") else wanted <= found
    if not hit:
        return "missed"
    return "correct" if found <= wanted else "extra"


def score(cases: list[dict], client) -> dict:
    rows = []
    for case in cases:
        spans = read_document("clause.txt", case["text"].encode()).spans
        doc = DocInput(case["id"], "clause.txt", "Supplier A", 1, spans)
        outcome = contract_terms.review_supplier("Supplier A", [doc], client, None, {"Supplier A": ""})
        rows.append({"id": case["id"], "verdict": judge(case, outcome),
                     "found": [t["kind"] for t in outcome["terms"]]})
    return {"cases": len(rows), "model": llm.MODEL, "rows": rows,
            **{v: sum(r["verdict"] == v for r in rows) for v in ("correct", "missed", "false_alarm", "extra", "incomplete")}}


def main() -> int:
    if not (llm.PROVIDER == "anthropic" and llm.available()):
        print("Not run: set LLM_PROVIDER=anthropic and ANTHROPIC_API_KEY.")
        return 1
    text = (ROOT / "evaluations" / "datasets" / "contract_terms.jsonl").read_text()
    report = score([json.loads(line) for line in text.splitlines() if line.strip()], agent.make_client())
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
