import json
import runpy
from pathlib import Path
from app import tracing


def test_session_grouping(client, h, demo_event):
    spans = client.get(f"/api/traces?event_id={demo_event}", headers=h["auditor"]).json()
    assert spans
    session = tracing.session_id(demo_event)
    assert session != tracing.session_id(demo_event + 1)
    assert all(s["attributes"]["session.id"] == session for s in spans)


def test_commercial_access(client, h):
    url = "/api/reliability/commercial"
    assert client.get(url, headers=h["Supplier D"]).status_code == 403
    assert client.get(url, headers=h["auditor"]).status_code == 200


def test_commercial_oracle():
    score = runpy.run_path(str(Path(__file__).resolve().parents[2]/"evaluations/commercial_score.py"))["evaluate"]
    expected = dict(known_pence=14500000, migration_pence=None, winner=None,
                    state="insufficient_evidence", ask_migration=True)
    assert score("", json.dumps(expected), json.dumps(expected))["score"] == 1
    for wrong in (None, "invalid", {}, dict(expected, migration_pence=0),
                  dict(expected, ask_migration=False), dict(expected, winner="Supplier D"),
                  dict(expected, known_pence=14800000)):
        assert not score("", wrong, expected)["score"]
    firm = dict(known_pence=15400000, migration_pence=900000, winner="Supplier A",
                state="verified_recommendation", ask_migration=False)
    original = dict(firm, known_pence=14800000, migration_pence=300000, winner="Supplier D")
    assert not score("", original, firm)["score"]
    assert score("", firm, firm)["score"] == 1
