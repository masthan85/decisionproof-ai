"""Future AGI ai-evaluation: faithfulness of each explanation sentence to the evidence it rests on."""
from __future__ import annotations

import re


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
