"""Optional language-model adapter.

DecisionProof runs fully without a model: extraction, arithmetic, thresholds and challenge are
deterministic. When LLM_PROVIDER and a key are set, the adapter can propose extra
cost lines from free text, which must then pass the provenance gate, and polish the wording
of clarification questions. DP_MODEL_REVIEW=1 opts in to tool selection and cited vetoes. It never calculates totals or decides a winner.

Status: implemented but not exercised in the build environment (no API key was available).
"""
from __future__ import annotations

import os
import time

import httpx

from .tracing import mask, span

PROVIDER = os.getenv("LLM_PROVIDER", "none").lower()     # none | openai | anthropic
MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini" if PROVIDER == "openai" else "claude-haiku-5-5")
# Indicative USD per million tokens, for the cost estimate shown in traces. Update to current list prices.
PRICES = {"gpt-4o-mini": (0.15, 0.60), "claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.00, 10.00),
          "claude-opus-5-6": (4.00, 20.00)}


def available() -> bool:
    return (PROVIDER == "openai" and bool(os.getenv("OPENAI_API_KEY"))) or \
           (PROVIDER == "anthropic" and bool(os.getenv("ANTHROPIC_API_KEY")))


def complete(system: str, user: str, event_id: int | None = None, purpose: str = "") -> str | None:
    if not available():
        return None
    with span(f"llm.{purpose or 'call'}", "LLM", event_id, **{"llm.model_name": MODEL, "llm.provider": PROVIDER}) as sp:
        sp.set_attribute("input.value", mask(f"{system}\n\n{user}"))
        t0 = time.perf_counter()
        try:
            if PROVIDER == "openai":
                r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=30,
                               headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                               json={"model": MODEL, "temperature": 0,
                                     "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
                r.raise_for_status()
                j = r.json()
                text = j["choices"][0]["message"]["content"]
                tin, tout = j["usage"]["prompt_tokens"], j["usage"]["completion_tokens"]
            else:
                r = httpx.post("https://api.anthropic.com/v1/messages", timeout=30,
                               headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"], "anthropic-version": "2023-06-01"},
                               json={"model": MODEL, "max_tokens": 16000, "system": system,
                                     "messages": [{"role": "user", "content": user}]})
                r.raise_for_status()
                j = r.json()
                if j.get("stop_reason") in ("max_tokens", "refusal"):
                    raise ValueError(j["stop_reason"])  # a cut-off or declined reply is no reply
                text = "".join(b["text"] for b in j["content"] if b.get("type") == "text")
                tin, tout = j["usage"]["input_tokens"], j["usage"]["output_tokens"]
        except Exception as exc:
            sp.set_attribute("decisionproof.error_category", "llm_unavailable")
            sp.set_attribute("decisionproof.fallback", "deterministic")
            status = getattr(getattr(exc, "response", None), "status_code", None)
            sp.set_attribute("decisionproof.error_detail", f"HTTP {status}" if status else type(exc).__name__)
            return None  # callers fall back to the deterministic path
        sp.set_attribute("output.value", mask(text))
        price = PRICES.get(MODEL)
        sp.set_attribute("llm.token_count.prompt", tin)
        sp.set_attribute("llm.token_count.completion", tout)
        if price is not None:
            pin, pout = price
            sp.set_attribute("decisionproof.estimated_cost_usd", round((tin * pin + tout * pout) / 1e6, 6))
        else:
            sp.set_attribute("decisionproof.cost_status", "unpriced")
        sp.set_attribute("decisionproof.latency_ms", round((time.perf_counter() - t0) * 1000, 1))
        return text

