"""Run from repo root: python evaluations/blind_run.py --offline > results.json.
Uses the production text reader and orchestrator. No network, database or LLM.
A positive is a firm price. Clarification relevance tests supplier and category.
Citation semantics proxy: cited raw passage, validated price and correct total.
Reversal pairs change a previous firm D price. Recovery adds a supplier reply
to each unresolved input. Latency excludes both extra runs. No model charges.
"""
import argparse
import contextlib
import hashlib
import json
import math
import statistics
import sys
import time
import types
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "apps/api")] + [
    str(p) for name in ("agents", "packages") for p in (ROOT / name).iterdir() if p.is_dir()
]


def bids(clause):
    for supplier, cost in zip("ABCD", (150000, 176000, 154000, 145000)):
        text = f"Licence: £{cost}\nImplementation: included\nSupport: included\nHosting: included\n"
        yield supplier, text + (clause if supplier == "D" else "Migration: included")


def evaluate(case, firm_only=True, revision=2):
    from app.orchestrator import DocInput, run
    from evidence_engine.readers import read_document

    def analyse(clause, reply=False):
        docs = []
        def add(key, supplier, body, context=None):
            name = key + ".txt"
            spans = read_document(name, body.encode()).spans
            docs.append(DocInput(key, name, supplier, revision if context else 1, spans, context_categories=context or []))
        for supplier, text in bids(clause):
            add(supplier, supplier, text)
        if reply:
            add("reply", "D", "Migration: £7500", ["migration"])
        return run(docs, list("ABCD"), term_months=case["term"], firm_only=firm_only)

    # Independent oracle using the versioned demo rates, rounded once to GBP pence.
    rates = dict(GBP="1", EUR="0.85", USD="0.79", INR="0.0094")
    firm = case["expected"] is not None
    target = None
    winner = None
    if firm:
        amount = Decimal(case["expected"]) * Decimal(rates[case["currency"]])
        target = 145000 + amount.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        winner = "A" if target > 150000 else "D" if target < 150000 else None
    start = time.perf_counter()
    a = analyse(case["clause"])
    elapsed = (time.perf_counter() - start) * 1000
    got = a.decision.recommended
    complete = a.costs["D"].complete
    amount_ok = complete and target == a.costs["D"].known_total.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    correct = got == winner and (amount_ok if firm else not complete)
    questions = [q for q in a.questions if q.get("ask")]
    relevant = sum(q.get("supplier") == "D" and "migration" in q.get("categories", []) and not firm
                   for q in questions)
    cited = any(l.evidence and l.evidence.gate == "passed" and l.evidence.document_id == "D"
                and l.evidence.quote and l.evidence.quote in case["clause"]
                for l in a.lines if l.supplier == "D" and l.category == "migration")
    row = dict(id=case["id"], expected_winner=winner, got=got, state=a.decision.state,
               expected_total=str(target) if firm else None, known_total=str(a.costs["D"].known_total),
               correct=correct, complete=complete, latency_ms=round(elapsed, 4),
               questions=len(questions), relevant=relevant,
               incorrect_verified=a.decision.state == "verified_recommendation" and not correct,
               citation_proxy=bool(cited and amount_ok))
    if winner:
        previous = analyse("Migration: £7500" if winner == "D" else "Migration: £3000")
        row["reversed"] = correct and previous.decision.recommended == ("A" if winner == "D" else "D")
    if not firm:
        fixed = analyse(case["clause"], reply=True)
        row["recovered"] = (got is None and not complete and fixed.decision.recommended == "A"
                            and fixed.costs["D"].complete and fixed.costs["D"].known_total == 152500)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true", help="Disable trace export and local spans")
    parser.add_argument("--budget", action="store_true", help="Allow labelled estimates for provisional budget comparisons")
    parser.add_argument("--dataset", choices=("blind", "audit100"), default="blind")
    parser.add_argument("--same-version", action="store_true", help="Keep conflicts unresolved with same-version evidence")
    args = parser.parse_args()
    if args.offline:
        trace = types.SimpleNamespace(set_attribute=lambda *a, **kw: None)
        sys.modules["app.tracing"] = types.SimpleNamespace(
            mask=lambda value: value, span=lambda *a, **kw: contextlib.nullcontext(trace))
    data = (ROOT / f"evaluations/{args.dataset}.jsonl").read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != (ROOT / f"evaluations/{args.dataset}.sha256").read_text().split()[0]:
        raise ValueError("Frozen input digest mismatch")
    rows = []
    for line in data.splitlines():
        case = json.loads(line)
        try:
            row = evaluate(case, firm_only=not args.budget, revision=1 if args.same_version else 2)
        except Exception as exc:
            row = dict(id=case["id"], crash=repr(exc))
        row["firm"] = case["expected"] is not None
        rows.append(row)
    valid = [r for r in rows if "crash" not in r]
    firm = [r for r in valid if r["firm"]]
    unknown = [r for r in valid if not r["firm"]]
    verified = [r for r in valid if r["state"] == "verified_recommendation"]
    times = sorted(r["latency_ms"] for r in valid)

    def score(group, field):
        return [sum(bool(r.get(field)) for r in group), len(group)]

    metrics = dict(
        correct=score(rows, "correct"), crashes=score(rows, "crash"),
        abstention=[sum(r["got"] is None for r in unknown), len(unknown)],
        false_positive=score(unknown, "complete"),
        false_negative=[sum(not r["complete"] for r in firm), len(firm)],
        incorrect_verified=score(verified, "incorrect_verified"),
        reversal=score([r for r in valid if "reversed" in r], "reversed"),
        clarification_relevance=[sum(r["relevant"] for r in valid), sum(r["questions"] for r in valid)],
        semantic_citation_proxy=score([r for r in valid if r["complete"]], "citation_proxy"),
        recovery=score(unknown, "recovered"),
        median_ms=statistics.median(times) if times else None,
        p95_ms=times[math.ceil(.95*len(times))-1] if times else None,
        model_cost_per_decision_gbp=0, model_calls=0,
        tool_failures=None, tool_failure_note="No external tools exercised. Engine errors counted under crashes.")
    print(json.dumps(dict(sha256=digest, same_version=args.same_version, firm_only=not args.budget, offline=args.offline, counts="numerator, denominator",
                          metrics=metrics, rows=rows), ensure_ascii=False))
    if len(valid) != len(rows):
        sys.exit(1)


if __name__ == "__main__":
    main()
