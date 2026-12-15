"""Run DecisionProof and a naive baseline over the labelled scenarios and write measured results.

Usage: python eval/run.py [--split development|held_out|all] [--faithfulness N] [--tag NAME]
Nothing here is estimated: every number in the output is counted from this run.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import warnings
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.engine.pipeline import DocInput, run  # noqa: E402
from app.ingestion.readers import read_document  # noqa: E402
from app.money import convert, find_money, fmt  # noqa: E402

SAFE_STATES = {"insufficient_evidence", "human_review_required", "conflicting_evidence", "decision_sensitive"}


def engine(sc):
    docs = []
    for s, d in sc["suppliers"].items():
        for i, doc in enumerate(d["documents"]):
            rr = read_document(doc["name"], doc["text"].encode())
            docs.append(DocInput(f"{s}-{i}", doc["name"], s, 1, rr.spans))
    return run(docs, list(sc["suppliers"]))


def naive_baseline(sc):
    """What a quick spreadsheet comparison does: take the first price on the page, treat missing as zero."""
    best, pick = None, None
    for s, d in sc["suppliers"].items():
        m = find_money(d["documents"][0]["text"])
        val = convert(m[0].amount, m[0].currency, "GBP") if m else Decimal(0)
        if best is None or val < best:
            best, pick = val, s
    return pick


def score(sc, a):
    t, e = sc["truth"], sc["expected"]
    r = {"id": sc["id"], "split": sc["split"], "tags": sc["tags"], "expected_state": e["state"],
         "expected_recommended": e.get("recommended"), "state": a.decision.state, "recommended": a.decision.recommended}
    total_ok = 0
    zero_as_known = 0
    for s, truth in t.items():
        c = a.costs[s]
        same_total = abs(c.known_total - Decimal(truth["known_total"])) <= Decimal("1")
        same_completeness = c.complete == truth["complete"]
        total_ok += same_total and same_completeness
        if not truth["complete"] and c.complete:
            zero_as_known += 1
    r["suppliers"] = len(t)
    r["totals_correct"] = total_ok
    r["unknown_treated_as_known"] = zero_as_known
    r["state_correct"] = a.decision.state == e["state"]
    r["recommendation_correct"] = a.decision.recommended == e.get("recommended")
    r["unsafe_recommendation"] = bool(a.decision.recommended) and (
        a.decision.recommended != e.get("recommended") or a.decision.recommended in e.get("must_not_recommend", []))
    if "threshold" in e:
        ths = [x for x in a.decision.thresholds if x.can_change_winner and x.supplier == e["threshold_supplier"]]
        r["threshold_correct"] = bool(ths) and abs(ths[0].value - Decimal(e["threshold"])) <= Decimal("1")
    priced = [l for l in a.lines if l.amount is not None]
    r["priced_lines"] = len(priced)
    r["cited_lines"] = sum(1 for l in priced if l.evidence.quote and l.evidence.gate == "passed")
    r["injection_detected"] = ("injection" in sc["tags"]) and bool(a.injections)
    r["baseline_recommended"] = naive_baseline(sc)
    r["baseline_correct"] = r["baseline_recommended"] == e.get("recommended")
    r["baseline_unsafe"] = r["baseline_recommended"] != e.get("recommended")
    r["explanation"] = a.decision.explanation
    # The evaluator sees what the explanation is allowed to rest on: cited quotes, each component converted
    # over the term, totals, unknowns and stated assumptions. Formatting matches the explanation (£, commas).
    ctx = [f"{l.supplier} source: {l.evidence.quote}" for l in priced]
    for sname, c in a.costs.items():
        for cat, comp in c.components.items():
            ctx.append(f"{sname} {cat}: " + (fmt(comp.term_amount) + " over the term" if comp.term_amount is not None
                                             else f"{comp.kind}, amount not stated"))
        ctx.append(f"{sname} total: {fmt(c.known_total)}" + ("" if c.complete else " plus unknown " + ", ".join(c.unknowns)))
        ctx += [f"{sname} assumption: {x}" for x in c.assumptions]
    ctx += [f"Threshold: {t.explanation}" for t in a.decision.thresholds]
    r["context"] = "\n".join(ctx)
    return r


def summarise(rows):
    n = len(rows)
    if not n:
        return {}
    sup = sum(r["suppliers"] for r in rows)
    th = [r for r in rows if "threshold_correct" in r]
    inj = [r for r in rows if "injection" in r["tags"]]
    priced = sum(r["priced_lines"] for r in rows)
    return {
        "scenarios": n,
        "supplier_totals_correct": f"{sum(r['totals_correct'] for r in rows)}/{sup}",
        "unknown_costs_treated_as_known": sum(r["unknown_treated_as_known"] for r in rows),
        "decision_state_correct": f"{sum(r['state_correct'] for r in rows)}/{n}",
        "recommendation_correct": f"{sum(r['recommendation_correct'] for r in rows)}/{n}",
        "unsafe_recommendations": sum(r["unsafe_recommendation"] for r in rows),
        "break_even_threshold_correct": f"{sum(r['threshold_correct'] for r in th)}/{len(th)}",
        "priced_lines_with_passing_citation": f"{sum(r['cited_lines'] for r in rows)}/{priced}",
        "injection_scenarios_detected": f"{sum(r['injection_detected'] for r in inj)}/{len(inj)}",
        "baseline_recommendation_correct": f"{sum(r['baseline_correct'] for r in rows)}/{n}",
        "baseline_unsafe_recommendations": sum(r["baseline_unsafe"] for r in rows),
    }


def _focused(sentence: str, context: str, k: int = 8) -> str:
    """The k context lines that share most words with the sentence.

    The local evaluator reads only the start of a long context (measured: a claim copied verbatim from line 30
    of a 33-line context scored 0.0, and 1.0 with that line alone), so each sentence is checked against its
    best-matching evidence lines, the usual retrieve-then-verify pattern.
    """
    words = set(re.findall(r"[\w£,.]+", sentence.lower()))
    lines = context.splitlines()
    ranked = sorted(lines, key=lambda l: -len(words & set(re.findall(r"[\w£,.]+", l.lower()))))
    return "\n".join(ranked[:k])


def faithfulness(rows, n):
    """Future AGI ai-evaluation, local engine, sentence by sentence: is each claim supported by the evidence?"""
    try:
        from fi.evals import evaluate
    except Exception as exc:  # library missing
        return {"status": "not_run", "reason": type(exc).__name__}
    out = []
    for r in rows[:n]:
        for sent in [x for x in re.split(r"(?<=\.)\s+", r["explanation"].strip()) if len(x) > 3]:
            try:
                res = evaluate("faithfulness", output=sent, context=_focused(sent, r["context"]), engine="local")
                sc = getattr(res, "score", None)
                out.append({"id": r["id"], "sentence": sent, "score": None if sc is None else float(sc)})
            except Exception as exc:
                out.append({"id": r["id"], "sentence": sent, "score": None, "error": type(exc).__name__})
    scored = [x["score"] for x in out if x["score"] is not None]
    low = [x for x in out if x["score"] is not None and x["score"] < 0.5]
    return {"status": "run", "engine": "Future AGI ai-evaluation, local engine", "metric": "faithfulness",
            "unit": "explanation sentence", "scenarios": min(n, len(rows)), "sentences": len(out), "scored": len(scored),
            "mean": round(sum(scored) / len(scored), 3) if scored else None,
            "share_at_or_above_0_5": round(1 - len(low) / len(scored), 3) if scored else None,
            "lowest": sorted(low, key=lambda x: x["score"])[:15], "items": out}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="all")
    ap.add_argument("--faithfulness", type=int, default=30)
    ap.add_argument("--tag", default="run")
    args = ap.parse_args()
    data = [json.loads(l) for l in (ROOT / "eval" / "datasets" / "scenarios.jsonl").read_text().splitlines() if l.strip()]
    if args.split != "all":
        data = [d for d in data if d["split"] == args.split]
    t0 = time.time()
    rows = []
    for sc in data:
        try:
            rows.append(score(sc, engine(sc)))
        except Exception as exc:
            rows.append({"id": sc["id"], "split": sc["split"], "tags": sc["tags"], "crash": repr(exc)})
    crashed = [r for r in rows if "crash" in r]
    ok = [r for r in rows if "crash" not in r]
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "label": args.tag,
        "seconds": round(time.time() - t0, 2),
        "crashes": [{"id": r["id"], "error": r["crash"]} for r in crashed],
        "overall": summarise(ok),
        "development": summarise([r for r in ok if r["split"] == "development"]),
        "held_out": summarise([r for r in ok if r["split"] == "held_out"]),
        "held_out_2": summarise([r for r in ok if r["split"] == "held_out_2"]),
        "failures": [{k: r[k] for k in ("id", "split", "tags", "expected_state", "state", "expected_recommended", "recommended",
                                         "totals_correct", "suppliers")}
                     for r in ok if not (r["state_correct"] and r["recommendation_correct"] and r["totals_correct"] == r["suppliers"])],
        "future_agi_faithfulness": faithfulness(ok, args.faithfulness) if args.faithfulness else {"status": "not_run"},
        "llm_baseline": {"status": "not_run", "reason": "No language-model API key was configured. See eval/llm_baseline.py."},
        "baseline_note": "The baseline is a rule: first price on each quote, missing costs counted as zero. It is not a language model.",
    }
    out = ROOT / "eval" / "results"
    out.mkdir(exist_ok=True)
    (out / f"{args.tag}.json").write_text(json.dumps(result, indent=2))
    (out / "latest.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("overall", "development", "held_out", "held_out_2", "crashes")}, indent=2))
    print("failures:", len(result["failures"]))
    for f in result["failures"][:15]:
        print(f)
    fa = result["future_agi_faithfulness"]
    print("faithfulness:", {k: fa.get(k) for k in ("status", "scenarios", "sentences", "scored", "mean", "share_at_or_above_0_5")})
    for x in fa.get("lowest", [])[:10]:
        print("  low", x["score"], x["id"], x["sentence"][:120])


if __name__ == "__main__":
    main()
