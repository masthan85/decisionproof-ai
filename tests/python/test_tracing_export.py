"""Future AGI registration. No provider access: register is replaced."""
import fi_instrumentation
from opentelemetry.sdk.trace import TracerProvider

from app import tracing


def test_observe_registration_sends_no_version_name(monkeypatch):
    seen = {}

    def register(**kwargs):
        seen.update(kwargs)
        return TracerProvider()

    monkeypatch.setattr(fi_instrumentation, "register", register)
    monkeypatch.setenv("FI_API_KEY", "test")
    monkeypatch.setenv("FI_SECRET_KEY", "test")
    monkeypatch.setattr(tracing, "_provider", None)
    monkeypatch.setattr(tracing, "_tracer", None)
    monkeypatch.setattr(tracing, "STATUS", dict(tracing.STATUS))
    tracing.setup()
    # Future AGI refuses a version name on an Observe project and the registration fails.
    assert seen and "project_version_name" not in seen
    assert tracing.STATUS["future_agi"] == "configured"
