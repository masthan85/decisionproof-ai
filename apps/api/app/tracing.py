"""OpenTelemetry tracing with Future AGI traceAI export when credentials are present.

Every span is also kept locally so the product can show its own trace view offline.
Supplier values can be masked before they leave the server (MASK_TRACE_VALUES=true).
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import json
import logging
import os
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

log = logging.getLogger("decisionproof.tracing")
WORKFLOW_VERSION = "decisionproof-workflow-1.1"
STATUS = {"future_agi": "not_configured", "detail": "Set FI_API_KEY and FI_SECRET_KEY to export traces to Future AGI."}
_provider: TracerProvider | None = None
_tracer = None


_pending: list[ReadableSpan] = []
_lock = threading.Lock()
_session_key = os.environ.get("DP_SESSION_SECRET", "").encode() or secrets.token_bytes(32)


def session_id(event_id: int) -> str:
    """Use a separate high-entropy key per database for cross-worker continuity."""
    return "dp-" + hmac.new(_session_key, str(event_id).encode(), "sha256").hexdigest()[:32]


class LocalStoreExporter(SpanExporter):
    """Buffers finished spans; flush() writes them once the request's own transaction has committed.

    Writing inside the request would contend with the request's open write lock on SQLite.
    """

    def export(self, spans: list[ReadableSpan]) -> SpanExportResult:
        with _lock:
            _pending.extend(spans)
        return SpanExportResult.SUCCESS

    def shutdown(self):
        flush()


def flush() -> int:
    from .db import SessionLocal, TraceSpan

    with _lock:
        spans = list(_pending)
        _pending.clear()
    if not spans:
        return 0
    try:
        with SessionLocal() as db:
            for s in spans:
                attrs = {k: (v if isinstance(v, (str, int, float, bool)) else json.dumps(v, default=str)) for k, v in (s.attributes or {}).items()}
                db.add(TraceSpan(
                    trace_id=format(s.context.trace_id, "032x"), span_id=format(s.context.span_id, "016x"),
                    parent_id=format(s.parent.span_id, "016x") if s.parent else None,
                    event_id=attrs.get("decisionproof.event_id"), name=s.name,
                    kind=str(attrs.get("fi.span.kind", attrs.get("decisionproof.kind", "CHAIN"))),
                    start=datetime.fromtimestamp(s.start_time / 1e9, tz=timezone.utc),
                    duration_ms=round((s.end_time - s.start_time) / 1e6, 3),
                    status="error" if s.status.status_code.name == "ERROR" else "ok",
                    # Legacy column maps to export_configured in the API, never an acknowledgement.
                    attributes=attrs, exported_to_future_agi=int(STATUS["future_agi"] == "configured")))
            db.commit()
    except Exception as exc:  # observability must never break the product
        log.warning("Could not store %d spans locally: %s", len(spans), type(exc).__name__)
        return 0
    return len(spans)


def shutdown() -> None:
    """Send buffered spans before a short-lived process exits."""
    if _provider is not None:
        _provider.force_flush()
    flush()


def setup() -> None:
    global _provider, _tracer
    if _provider is not None:
        return
    if os.getenv("FI_API_KEY") and os.getenv("FI_SECRET_KEY"):
        try:
            from fi_instrumentation import register
            from fi_instrumentation.fi_types import ProjectType

            _provider = register(project_name=os.getenv("FI_PROJECT_NAME", "decisionproof-ai"),
                                 project_type=ProjectType.OBSERVE,  # an Observe project takes no version name
                                 set_global_tracer_provider=False, verbose=False)
            STATUS.update(future_agi="configured", detail="Exporter configured. Confirm delivery in Future AGI.")
        except Exception as exc:  # never let observability break the product
            log.warning("Future AGI registration failed: %s", exc)
            STATUS.update(future_agi="error", detail=f"Registration failed: {type(exc).__name__}. Tracing continues locally.")
            _provider = TracerProvider()
    else:
        _provider = TracerProvider()
    _provider.add_span_processor(SimpleSpanProcessor(LocalStoreExporter()))
    _tracer = _provider.get_tracer("decisionproof", WORKFLOW_VERSION)


def mask(value):
    if os.getenv("MASK_TRACE_VALUES", "true").lower() != "true":
        return value
    return "masked:" + hashlib.sha256(str(value).encode()).hexdigest()[:10]


_muted: ContextVar[bool] = ContextVar("dp_muted", default=False)


@contextmanager
def muted():
    """Hypothetical runs are not events worth tracing: they would crowd out the real ones."""
    token = _muted.set(True)
    try:
        yield
    finally:
        _muted.reset(token)


@contextmanager
def span(name: str, kind: str = "CHAIN", event_id: int | None = None, **attrs):
    """kind follows Future AGI span kinds: CHAIN, AGENT, TOOL, LLM, RETRIEVER, EVALUATOR, GUARDRAIL."""
    setup()
    if _muted.get():
        yield trace.INVALID_SPAN  # accepts attributes and records nothing
        return
    t0 = time.perf_counter()
    with _tracer.start_as_current_span(name, record_exception=False, set_status_on_exception=False) as sp:
        sp.set_attribute("fi.span.kind", kind)
        sp.set_attribute("decisionproof.workflow_version", WORKFLOW_VERSION)
        if event_id is not None:
            sp.set_attribute("session.id", session_id(event_id))
            sp.set_attribute("decisionproof.event_id", event_id)
        for k, v in attrs.items():
            if v is not None:
                sp.set_attribute(k, v if isinstance(v, (str, int, float, bool)) else json.dumps(v, default=str))
        try:
            yield sp
            sp.set_attribute("decisionproof.tool_status", "ok")
        except Exception as exc:
            sp.set_attribute("decisionproof.tool_status", "error")
            sp.set_attribute("decisionproof.error_category", type(exc).__name__)
            sp.set_status(trace.Status(trace.StatusCode.ERROR, type(exc).__name__))
            raise
        finally:
            sp.set_attribute("decisionproof.latency_ms", round((time.perf_counter() - t0) * 1000, 3))
