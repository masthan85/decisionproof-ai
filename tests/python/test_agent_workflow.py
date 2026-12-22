"""The agent inside the product: off by default, reused for unchanged evidence, drafts still need approval."""
from types import SimpleNamespace as NS

import pytest

from app import agent, llm
from app.db import DecisionVersion, SessionLocal

from test_agent import use


class Counting:
    """Drafts one question for each new review, then stops."""

    def __init__(self, supplier=None, category=None, fail=False):
        self.runs, self.fail, self.draft = 0, fail, (supplier, category)
        self.messages = self

    def create(self, **request):
        first = len(request["messages"]) == 1
        if first:
            self.runs += 1
        if self.fail:
            raise TimeoutError()
        usage = NS(input_tokens=1, output_tokens=1)
        if first and self.draft[0]:
            return NS(stop_reason="tool_use", usage=usage, content=[use(
                "draft_question", supplier=self.draft[0], category=self.draft[1],
                question="Please confirm one fixed figure for this cost.")])
        return NS(stop_reason="end_turn", usage=usage, content=[])


def switch_on(monkeypatch, client):
    monkeypatch.setenv("DP_AGENT", "1")
    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only")
    monkeypatch.setattr(llm, "complete", lambda *a, **k: None)
    monkeypatch.setattr(agent, "make_client", lambda: client)


def versions(event):
    with SessionLocal() as db:
        return db.query(DecisionVersion).filter_by(event_id=event).order_by(DecisionVersion.version).all()


def analyse(client, h, event):
    r = client.post(f"/api/events/{event}/analyse", headers=h["buyer"])
    assert r.status_code == 200, r.text


@pytest.fixture()
def counting(monkeypatch):
    fake = Counting("Supplier B", "migration")
    switch_on(monkeypatch, fake)
    return fake


def test_unchanged_evidence_reuses_agent_result(counting, client, h, demo_event):
    before = len(versions(demo_event))
    runs = counting.runs
    analyse(client, h, demo_event)
    assert runs == 1 and counting.runs == 1
    assert len(versions(demo_event)) == before
    assert versions(demo_event)[-1].snapshot["agent"]["result"]["status"] == "completed"


def test_failed_review_is_retried_next_time(monkeypatch, client, h, demo_event):
    fake = Counting(fail=True)
    switch_on(monkeypatch, fake)
    analyse(client, h, demo_event)
    assert versions(demo_event)[-1].snapshot["agent"]["result"]["status"] == "incomplete"
    fake.fail = False
    analyse(client, h, demo_event)
    assert fake.runs == 2
    assert versions(demo_event)[-1].snapshot["agent"]["result"]["status"] == "completed"


def test_drafted_question_reaches_the_buyer_as_a_draft(counting, client, h, demo_event):
    rows = client.get(f"/api/events/{demo_event}/clarifications", headers=h["buyer"]).json()
    rows = rows["clarifications"] if isinstance(rows, dict) else rows
    assert rows and all(r["status"] == "draft" for r in rows)
    assert any(r["question"] == "Please confirm one fixed figure for this cost." for r in rows)


def test_agent_replaces_an_existing_draft(monkeypatch, client, h, demo_event):
    switch_on(monkeypatch, Counting("Supplier B", "migration"))
    analyse(client, h, demo_event)
    rows = client.get(f"/api/events/{demo_event}/clarifications", headers=h["buyer"]).json()
    rows = rows["clarifications"] if isinstance(rows, dict) else rows
    assert any(r["question"] == "Please confirm one fixed figure for this cost." and r["status"] == "draft" for r in rows)


def test_off_by_default(monkeypatch, client, h, demo_event):
    fake = Counting()
    monkeypatch.setattr(agent, "make_client", lambda: fake)
    analyse(client, h, demo_event)
    assert fake.runs == 0 and "agent" not in versions(demo_event)[-1].snapshot


def test_enabled_without_a_key_behaves_as_before(monkeypatch, client, h, demo_event):
    fake = Counting()
    monkeypatch.setenv("DP_AGENT", "1")
    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(agent, "make_client", lambda: fake)
    analyse(client, h, demo_event)
    assert fake.runs == 0 and "agent" not in versions(demo_event)[-1].snapshot


def test_what_if_never_calls_the_agent(counting, client, h, demo_event):
    runs = counting.runs
    r = client.get(f"/api/events/{demo_event}/sensitivity", headers=h["buyer"])
    assert r.status_code == 200 and counting.runs == runs


def test_reanalysing_unchanged_documents_adds_no_version(client, h, demo_event):
    before = len(versions(demo_event))
    analyse(client, h, demo_event)
    assert len(versions(demo_event)) == before
