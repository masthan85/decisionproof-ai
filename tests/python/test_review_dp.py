"""Defects from the 1 January 2027 independent review (DP-01 to DP-06)."""
import pytest

from app import contract_terms as ct, explain
from app.workflow import snapshot

from conftest import run, text_doc
from test_assurance import A, B, get, ready, status

NAMES = {"Supplier A": ""}


class Quiet:
    """A model that has nothing to record."""
    class messages:
        @staticmethod
        def create(**_):
            class Usage:
                input_tokens = output_tokens = 1

            class Response:
                stop_reason, content, usage = "end_turn", [], Usage
            return Response


def unreadable(name="Appendix.pdf"):
    d = text_doc("Supplier A", "x")
    d.name, d.spans = name, None
    return d


def read(docs):
    return ct.review_supplier("Supplier A", docs, Quiet, None, NAMES)


def test_nothing_to_read_is_not_a_completed_review():
    assert read([])["status"] == "not_reviewed"
    assert read([unreadable()])["status"] == "not_reviewed"


def test_an_unreadable_appendix_makes_the_review_partial_and_is_named():
    out = read([text_doc("Supplier A", "The notice period is 90 days."), unreadable()])
    assert out["status"] == "partial" and out["not_read"] == ["Appendix.pdf"]


def test_a_newer_unreadable_version_replaces_the_readable_one():
    old = text_doc("Supplier A", "The notice period is 90 days.")
    new = unreadable(old.name)
    new.version = old.version + 1
    assert read([old, new])["status"] == "not_reviewed"


def test_everything_read_is_completed():
    out = read([text_doc("Supplier A", "The notice period is 90 days.")])
    assert out["status"] == "completed" and out["not_read"] == []


def reading(passage_text, kind):
    d = text_doc("Supplier A", passage_text)
    r = ct._Reading("Supplier A", {"p1": (d, d.spans[0])}, NAMES)
    return r.record_term(passage="p1", kind=kind, quote=passage_text, question="")


@pytest.mark.parametrize("kind,text", [
    ("liability_cap", "Our total liability is limited to the annual fee."),
    ("renewal", "The agreement renews automatically each year."),
    ("notice", "Either party may end it on 90 days' notice."),
    ("termination", "You may terminate for material breach."),
    ("exit_fee", "A data export fee of £4,000 applies on leaving."),
    ("price_change", "Prices increase by 5% each April."),
])
def test_a_quote_that_speaks_of_its_category_is_recorded(kind, text):
    assert reading(text, kind) == "recorded"


@pytest.mark.parametrize("kind", ["liability_cap", "renewal", "exit_fee", "price_change"])
def test_a_quote_filed_under_the_wrong_category_is_refused(kind):
    assert reading("The notice period is 90 days.", kind).startswith("not recorded")


def snap():
    docs = [text_doc("Supplier A", A), text_doc("Supplier B", B)]
    return snapshot(run(docs, ["Supplier A", "Supplier B"], firm_only=True, approved_hash="x", current_hash="x"))


@pytest.mark.parametrize("claim", ["No winner can be justified yet.", "No supplier has a complete, cited total.",
                                   "Cost cannot separate them.", "No recommendation until the conflict is resolved.", ""])
def test_a_claim_that_contradicts_the_decision_is_flagged(claim):
    s = snap()
    assert s["decision"]["recommended"] == "Supplier A"
    s["decision"]["explanation"] = claim
    assert explain.problems(s)


def test_a_recommendation_without_its_comparison_is_flagged():
    s = snap()
    s["decision"]["explanation"] = "Every figure in its total is cited and no open gap can change the result."
    assert explain.problems(s)


def test_adding_a_supplier_makes_the_contract_terms_out_of_date(client, h):
    from app.db import SessionLocal, TermReview
    from app.workflow import _terms_manifest, contract_terms_view
    ev = ready(client, h)
    with SessionLocal() as db:
        from app.db import Event
        event = db.get(Event, ev)
        db.merge(TermReview(event_id=ev, manifest=_terms_manifest(db, event), result={"suppliers": []}, created_by="t"))
        db.commit()
        assert contract_terms_view(db, event)["stale"] is False
        from app.workflow import add_supplier
        add_supplier(db, event, "Supplier C")
        db.commit()
        assert contract_terms_view(db, event)["stale"] is True


def test_an_ineligible_supplier_is_not_used_to_negotiate(client, h):
    ev = ready(client, h)
    client.put(f"/api/events/{ev}/suppliers/Supplier B/eligibility", headers=h["buyer"],
               json={"eligibility": "ineligible", "note": "No UK data residency."})
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    pack = get(client, h, ev)
    assert [n["supplier"] for n in pack["negotiation"]] in ([], ["Supplier A"])
    assert all(p["above_lowest"] is None for n in pack["negotiation"] for p in n["points"])


def test_an_altered_audit_log_blocks_approval(client, h):
    from app.db import AuditEntry, SessionLocal
    ev = ready(client, h)
    for name in ("Supplier A", "Supplier B"):
        client.put(f"/api/events/{ev}/suppliers/{name}/eligibility", headers=h["buyer"],
                   json={"eligibility": "confirmed", "note": "Checked the response."})
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    version = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["analysis"]["version"]
    with SessionLocal() as db:
        row = db.query(AuditEntry).filter(AuditEntry.event_id == ev).order_by(AuditEntry.id).first()
        row.actor = "someone else"
        db.commit()
    r = client.post(f"/api/events/{ev}/award", headers=h["approver"], json={"action": "approve", "version": version})
    assert r.status_code == 409 and "audit log" in r.text


def test_a_bundled_price_is_not_used_as_the_lowest_quote(client, h):
    bundled = "Licence is £90,000 for 36 months. Implementation, support, data migration and hosting are included."
    pack = get(client, h, ready(client, h, b=bundled))
    for n in pack["negotiation"]:
        assert all(p["category"] == "licence" for p in n["points"] if p["above_lowest"])


def test_the_evaluation_clauses_are_not_refused_by_the_category_check():
    import json
    from pathlib import Path
    for line in Path("evaluations/datasets/contract_terms.jsonl").read_text().splitlines():
        case = json.loads(line)
        accepted = [k for k in case["kinds"] if reading(case["text"], k) == "recorded"]
        assert accepted if case.get("any_of") else accepted == case["kinds"], case
