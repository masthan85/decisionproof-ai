"""Assurance checks, stress tests and negotiation points: code only, and they change nothing."""
import copy

import pytest

from app import explain
from app.workflow import snapshot

from conftest import SUPPLIERS, demo_docs, run, text_doc
from test_review_api import new_event

A = "Licence is £30,000 per year. Implementation is £20,000 one-off. Support is £5,000 per year. Data migration is £5,000 one-off. Hosting is £5,000 per year."
B = A.replace("£30,000", "£40,000").replace("Implementation is £20,000", "Implementation is £10,000")


def snap(a=A, b=B):
    docs = [text_doc("Supplier A", a), text_doc("Supplier B", b)]
    return snapshot(run(docs, ["Supplier A", "Supplier B"], firm_only=True, approved_hash="x", current_hash="x"))


def demo_snap():
    return snapshot(run(demo_docs(), SUPPLIERS, firm_only=True, approved_hash="x", current_hash="x"))


@pytest.mark.parametrize("make", [snap, demo_snap])
def test_the_engines_own_explanation_is_supported(make):
    assert explain.problems(make()) == []


@pytest.mark.parametrize("old,new", [("under", "over"), ("Supplier D beats Supplier A", "Supplier A beats Supplier D"),
                                     ("migration", "hosting"), ("£5,000", "£50,000"), ("beats", "does not beat")])
def test_a_claim_the_figures_do_not_support_is_flagged(old, new):
    s = demo_snap()
    assert old in s["decision"]["explanation"]
    s["decision"]["explanation"] = s["decision"]["explanation"].replace(old, new, 1)
    assert explain.problems(s)


@pytest.mark.parametrize("old,new", [("Supplier A has", "Supplier B has"), ("below Supplier B", "below Supplier C"),
                                     ("below", "above")])
def test_a_wrong_comparison_is_flagged(old, new):
    s = snap()
    assert old in s["decision"]["explanation"], s["decision"]["explanation"]
    s["decision"]["explanation"] = s["decision"]["explanation"].replace(old, new, 1)
    assert explain.problems(s)


def url(ev):
    return f"/api/events/{ev}/assurance"


def ready(client, h, a=A, b=B):
    ev = new_event(client, h, Supplier_A=a, Supplier_B=b)
    client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"])
    client.post(f"/api/events/{ev}/analyse", headers=h["buyer"])
    return ev


def get(client, h, ev):
    r = client.get(url(ev), headers=h["buyer"])
    assert r.status_code == 200, r.text
    return r.json()


def status(pack):
    return {c["id"]: c["status"] for c in pack["checks"]}


def test_it_says_what_is_still_outstanding_and_then_ready(client, h):
    ev = ready(client, h)
    pack = get(client, h, ev)
    assert status(pack)["requirements"] == "attention" and not pack["ready"]
    for name in ("Supplier A", "Supplier B"):
        client.put(f"/api/events/{ev}/suppliers/{name}/eligibility", headers=h["buyer"],
                   json={"eligibility": "confirmed", "note": "Checked the response."})
    pack = get(client, h, ev)
    assert pack["ready"], pack["checks"]
    assert status(pack)["replay"] == "pass" and status(pack)["audit"] == "pass" and status(pack)["explanation"] == "pass"
    assert status(pack)["contract_terms"] == "not_done"  # advisory, so it does not hold readiness


def test_new_documents_make_the_analysis_out_of_date(client, h):
    ev = ready(client, h)
    client.post(f"/api/events/{ev}/documents", headers=h["buyer"], data={"supplier": "Supplier A"},
                files={"file": ("note.txt", b"A further note about the quotation.")})
    pack = get(client, h, ev)
    assert status(pack)["current"] == "attention" and not pack["ready"]


def test_before_any_analysis_nothing_is_ready(client, h):
    pack = get(client, h, new_event(client, h, Supplier_A=A))
    assert not pack["ready"] and pack["stress"] is None and pack["negotiation"] == []


def test_the_stress_test_gives_the_margin_and_the_other_terms(client, h):
    # Over 36 months A leads by £20,000; over 12 months its higher one-off cost outweighs that saving.
    pack = get(client, h, ready(client, h))
    margin = pack["stress"]["margins"][0]
    assert margin["rival"] == "Supplier B" and margin["gap"] == "20000.00"
    by_months = {t["months"]: t["recommended"] for t in pack["stress"]["terms"]}
    assert by_months[36] == "Supplier A" and by_months[60] == "Supplier A"
    assert set(by_months) >= {12, 24, 36, 48, 60}


def test_a_shorter_term_can_change_the_winner(client, h):
    b = A.replace("£30,000", "£34,000").replace("Implementation is £20,000", "Implementation is £10,000")
    pack = get(client, h, ready(client, h, b=b))
    by_months = {t["months"]: t["recommended"] for t in pack["stress"]["terms"]}
    assert by_months[36] == "Supplier A" and by_months[24] != "Supplier A"


def test_negotiation_asks_never_mention_another_supplier_or_its_price(client, h):
    pack = get(client, h, ready(client, h))
    a = next(n for n in pack["negotiation"] if n["supplier"] == "Supplier A")
    point = next(p for p in a["points"] if p["category"] == "implementation")
    assert point["above_lowest"] == "10000.00" and point["source"]
    assert "Supplier B" not in point["ask"] and "10,000" not in point["ask"] and "£20,000" in point["ask"]


def test_checking_changes_nothing_and_suppliers_cannot_see_it(client, h):
    ev = ready(client, h)
    before = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()
    get(client, h, ev)
    assert client.get(f"/api/events/{ev}", headers=h["buyer"]).json() == before
    supplier = next(k for k in h if k.startswith("Supplier"))
    assert client.get(url(ev), headers=h[supplier]).status_code in (403, 404)
