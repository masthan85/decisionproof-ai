"""API behaviour raised by the independent review."""
import secrets

import pytest
from sqlalchemy import func, select

from app.db import SessionLocal, TraceSpan


def span_count():
    with SessionLocal() as db:
        return db.scalar(select(func.count(TraceSpan.id)))


def new_event(client, h, **suppliers):
    ev = client.post("/api/events", headers=h["buyer"], json={
        "title": "Review case", "requirement": "We need a data platform with support for three years."}).json()["id"]
    for name, text in suppliers.items():
        name = name.replace("_", " ")
        client.post(f"/api/events/{ev}/suppliers", headers=h["buyer"], json={"name": name})
        client.post(f"/api/events/{ev}/documents", headers=h["buyer"], data={"supplier": name},
                    files={"file": (f"{name}.txt", text.encode())})
    return ev


def test_hypothetical_runs_write_no_spans(client, h, demo_event):
    before = span_count()
    curves = client.get(f"/api/events/{demo_event}/sensitivity", headers=h["buyer"]).json()["curves"]
    assert curves
    client.post(f"/api/events/{demo_event}/whatif", headers=h["buyer"], json={"overrides": {curves[0]["key"]: "1"}})
    client.post(f"/api/events/{demo_event}/scenarios", headers=h["buyer"], json={"scenarios": [{"name": "one"}]})
    assert span_count() == before


def test_the_example_configuration_masks_traces():
    from pathlib import Path

    example = (Path(__file__).resolve().parents[2] / ".env.example").read_text(encoding="utf-8")
    assert "MASK_TRACE_VALUES=true" in example.splitlines()


def test_the_analysis_trigger_is_masked_in_traces(client, h, demo_event, monkeypatch):
    monkeypatch.setenv("MASK_TRACE_VALUES", "true")
    client.post(f"/api/events/{demo_event}/analyse", headers=h["buyer"])
    with SessionLocal() as db:
        spans = db.scalars(select(TraceSpan).where(TraceSpan.event_id == demo_event, TraceSpan.name == "agent.analyse")).all()
        assert spans[-1].attributes["decisionproof.trigger"].startswith("masked:")


@pytest.mark.parametrize("change", [
    {"base_currency": "XYZ"}, {"term_months": "three years"}, {"weights": {"cost": "lots"}},
    {"required_cost_categories": "licence"}, {"required_cost_categories": ["snacks"]}, {"mode": "cheapest"},
])
def test_invalid_criteria_are_refused_with_422(client, h, change):
    ev = new_event(client, h)
    criteria = client.get(f"/api/events/{ev}", headers=h["buyer"]).json()["criteria"]
    reply = client.put(f"/api/events/{ev}/criteria", headers=h["buyer"], json={"criteria": {**criteria, **change}})
    assert reply.status_code == 422, reply.text


def test_request_for_quotation_cannot_be_approved_after_an_award(client, h, demo_event):
    version = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()["analysis"]["version"]
    assert client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={
        "action": "reject", "version": version, "reason": "Nobody meets the need this year."}).status_code == 200
    assert client.post(f"/api/events/{demo_event}/rfq/approve", headers=h["buyer"], json={}).status_code == 409


def test_nothing_is_verified_before_the_criteria_are_approved(client, h):
    quote = "Licence is £30,000 per year. Implementation, support, migration and hosting are included."
    ev = new_event(client, h, Supplier_A=quote, Supplier_B=quote.replace("30,000", "40,000"))
    assert client.post(f"/api/events/{ev}/analyse", headers=h["buyer"]).json()["state"] != "verified_recommendation"


def test_an_override_records_the_open_findings(client, h, demo_event):
    data = client.get(f"/api/events/{demo_event}", headers=h["buyer"]).json()
    award = client.post(f"/api/events/{demo_event}/award", headers=h["approver"], json={
        "action": "override", "version": data["analysis"]["version"], "supplier": "Supplier B",
        "reason": "Existing relationship and proven delivery."}).json()
    expected = sorted({f["code"] for f in data["analysis"]["findings"] if f["severity"] in ("critical", "major")})
    assert expected and sorted({f["code"] for f in award["open_findings"]}) == expected
