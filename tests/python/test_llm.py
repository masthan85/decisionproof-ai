"""The optional model adapter: request shape, price estimate and what reaches the trace."""
from contextlib import contextmanager

from app import llm, tracing


def _anthropic(monkeypatch):
    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.setattr(llm, "MODEL", "claude-haiku-5-5")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only")


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_anthropic_request_has_no_sampling_params(monkeypatch):
    seen = {}

    def fake_post(url, **kw):
        seen.update(kw["json"])
        raise RuntimeError("stop here")

    _anthropic(monkeypatch)
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    assert llm.complete("s", "u") is None
    assert not {"temperature", "top_p", "top_k"} & set(seen)


def test_haiku_price():
    assert llm.PRICES["claude-haiku-5-5"] == (0.10, 0.50)


def test_reply_text_comes_from_text_blocks_and_is_traced(monkeypatch):
    seen = {}

    class Span:
        def set_attribute(self, k, v):
            seen[k] = v

    @contextmanager
    def fake_span(*a, **k):
        yield Span()

    body = {"content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": "hello"}],
            "usage": {"input_tokens": 1, "output_tokens": 2}}
    _anthropic(monkeypatch)
    monkeypatch.setenv("MASK_TRACE_VALUES", "false")
    monkeypatch.setattr(llm, "span", fake_span)
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: Reply(body))
    assert llm.complete("be brief", "say hello") == "hello"
    assert "say hello" in seen["input.value"] and seen["output.value"] == "hello"


def test_shutdown_flushes_the_exporter_and_the_local_store(monkeypatch):
    done = []

    class Provider:
        def force_flush(self):
            done.append("provider")

    monkeypatch.setattr(tracing, "_provider", Provider())
    monkeypatch.setattr(tracing, "flush", lambda: done.append("local"))
    tracing.shutdown()
    assert done == ["provider", "local"]


def test_truncated_reply_is_not_used(monkeypatch):
    body = {"content": [{"type": "text", "text": "Please confirm the"}], "stop_reason": "max_tokens",
            "usage": {"input_tokens": 1, "output_tokens": 2}}
    _anthropic(monkeypatch)
    monkeypatch.setattr(llm.httpx, "post", lambda url, **kw: Reply(body))
    assert llm.complete("s", "u") is None
