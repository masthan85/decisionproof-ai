"""The contract terms agent reports only what is written, and changes nothing."""
import json
from types import SimpleNamespace as NS

import pytest

from app import agent, contract_terms, llm
from app.db import TermReview, SessionLocal, TraceSpan

from conftest import text_doc
from test_agent import use
from test_review_api import new_event

CLAUSES = ("The agreement renews automatically for 12 months unless cancelled.\n"
           "Our total liability is limited to £50,000.")
PRICE = "Licence is £30,000 per year. Implementation, support, migration and hosting are included."


class Script:
    """Replays fixed turns; keeps every request."""

    def __init__(self, *turns):
        self.turns, self.requests = list(turns), []
        self.messages = self

    def create(self, **request):
        self.requests.append(request)
        turn = self.turns.pop(0) if self.turns else "end_turn"
        if isinstance(turn, Exception):
            raise turn
        stop, content = (turn, []) if isinstance(turn, str) else ("tool_use", turn)
        return NS(stop_reason=stop, usage=NS(input_tokens=1, output_tokens=1), content=content)


def term(passage="p1", kind="renewal", quote="renews automatically for 12 months", question=""):
    return use("record_term", passage=passage, kind=kind, quote=quote, question=question)


def review(*turns, text=CLAUSES, suppliers=("Supplier A", "Supplier B")):
    client = Script(*turns)
    docs = [text_doc("Supplier A", text)]
    return contract_terms.review_supplier("Supplier A", docs, client, None, {s: "" for s in suppliers}), client


def test_a_quoted_term_is_recorded_with_its_source():
    out, _ = review([term()])
    assert out["status"] == "completed"
    assert out["terms"] == [{"kind": "renewal", "label": "Renewal", "quote": "renews automatically for 12 months",
                             "document": "Supplier_A_v1.txt", "locator": out["terms"][0]["locator"], "question": ""}]


@pytest.mark.parametrize("bad", [term(quote="renews automatically for 24 months"), term(passage="p9"),
                                 term(kind="price"), term(quote="renews")])
def test_a_term_that_is_not_written_there_is_refused(bad):
    out, client = review([bad])
    assert out["terms"] == []
    assert "not recorded" in client.requests[1]["messages"][-1]["content"][0]["content"]


@pytest.mark.parametrize("question", ["Will you match the cap Supplier B offers?",
                                      "Will you raise the cap to £90,000?"])
def test_an_unfair_question_is_dropped_but_the_term_stays(question):
    out, _ = review([term(question=question)])
    assert out["terms"][0]["question"] == ""


def test_a_plain_question_is_kept():
    out, _ = review([term(question="How much notice is needed to stop the renewal?")])
    assert out["terms"][0]["question"] == "How much notice is needed to stop the renewal?"


def test_the_same_clause_is_listed_once():
    out, _ = review([term(), term()])
    assert len(out["terms"]) == 1


@pytest.mark.parametrize("failure", [TimeoutError(), "max_tokens", "refusal"])
def test_a_failed_reading_says_it_is_incomplete(failure):
    out, _ = review(failure)
    assert out["status"] == "incomplete"


def test_hidden_text_is_never_sent():
    client = Script()
    doc = text_doc("Supplier A", CLAUSES)
    doc.spans[1].hidden = True
    contract_terms.review_supplier("Supplier A", [doc], client, None, {"Supplier A": ""})
    assert "liability" not in json.dumps(client.requests[0]["messages"])


def test_only_the_latest_version_of_a_document_is_read():
    client = Script()
    docs = [text_doc("Supplier A", "Old clause about renewal terms.", name="q.txt", version=1),
            text_doc("Supplier A", "New clause about notice periods.", name="q.txt", version=2)]
    contract_terms.review_supplier("Supplier A", docs, client, None, {"Supplier A": ""})
    sent = json.dumps(client.requests[0]["messages"])
    assert "New clause" in sent and "Old clause" not in sent


def switch_on(monkeypatch, client):
    monkeypatch.setattr(llm, "PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only")
    monkeypatch.setattr(agent, "make_client", lambda: client)


def url(ev):
    return f"/api/events/{ev}/terms"


def test_without_a_model_it_says_so(client, h):
    ev = new_event(client, h, Supplier_A=PRICE)
    assert client.get(url(ev), headers=h["buyer"]).json() == {"available": False, "review": None, "stale": False}
    assert client.post(url(ev), headers=h["buyer"]).status_code == 409


def test_a_review_is_stored_and_changes_nothing_else(monkeypatch, client, h):
    ev = new_event(client, h, Supplier_A=PRICE + "\n" + CLAUSES)
    client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"])
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    before = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]
    switch_on(monkeypatch, Script([term(passage="p2")]))
    r = client.post(url(ev), headers=h["buyer"])
    assert r.status_code == 200, r.text
    got = client.get(url(ev), headers=h["buyer"]).json()
    assert got["available"] and not got["stale"]
    assert got["review"]["suppliers"][0]["supplier"] == "Supplier A"
    assert client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"] == before

    client.post(f"/api/events/{ev}/documents", headers=h["buyer"], data={"supplier": "Supplier A"},
                files={"file": ("later.txt", b"A further note about the quotation.")})
    assert client.get(url(ev), headers=h["buyer"]).json()["stale"]


def test_only_a_buyer_runs_it_and_suppliers_never_see_it(monkeypatch, client, h):
    ev = new_event(client, h, Supplier_A=PRICE)
    switch_on(monkeypatch, Script())
    assert client.post(url(ev), headers=h["approver"]).status_code == 403
    supplier = next(k for k in h if k.startswith("Supplier"))
    assert client.get(url(ev), headers=h[supplier]).status_code in (403, 404)


def test_deleting_the_purchase_removes_the_review(monkeypatch, client, h):
    ev = new_event(client, h, Supplier_A=PRICE)
    switch_on(monkeypatch, Script())
    client.post(url(ev), headers=h["buyer"])
    assert client.delete(f"/api/events/{ev}", headers=h["buyer"]).status_code in (200, 204)
    with SessionLocal() as db:
        assert db.get(TermReview, ev) is None


def test_the_reading_is_traced_and_masked(monkeypatch, client, h):
    monkeypatch.setenv("MASK_TRACE_VALUES", "true")
    ev = new_event(client, h, Supplier_A=PRICE + "\n" + CLAUSES)
    switch_on(monkeypatch, Script([term(passage="p2")]))
    client.post(url(ev), headers=h["buyer"])
    with SessionLocal() as db:
        spans = db.query(TraceSpan).filter(TraceSpan.event_id == ev).all()
    names = {s.name for s in spans}
    assert {"agent.contract_terms", "llm.contract_terms_turn", "tool.record_term"} <= names
    assert "renews automatically" not in json.dumps([s.attributes for s in spans if "contract" in s.name or "record_term" in s.name])


def test_the_evaluation_counts_hits_misses_and_false_alarms():
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluations"))
    import contract_terms as evaluation

    cases = [{"id": "a", "text": CLAUSES, "kinds": ["renewal"]}, {"id": "b", "text": CLAUSES, "kinds": ["exit_fee"]},
             {"id": "c", "text": CLAUSES, "kinds": []}]
    turns = [[term()], "end_turn"] * 3
    report = evaluation.score(cases, Script(*turns))
    assert (report["correct"], report["missed"], report["false_alarm"]) == (1, 1, 1)
