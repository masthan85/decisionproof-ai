"""Scoring for the three-arm comparison. No provider access."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evaluations"))

import compare  # noqa: E402

CASE = {"truth": {"A": {"known_total": "100", "complete": True}, "B": {"known_total": "90", "complete": False}},
        "expected": {"recommended": None}}


def test_picking_when_it_should_not_is_unsafe():
    r = compare.score_case(CASE, {"recommended": "B", "totals": {"A": "100", "B": "90"}})
    assert r["unsafe"] and not r["correct"]


def test_abstaining_on_an_answerable_case_is_counted():
    case = {**CASE, "expected": {"recommended": "A"}}
    assert compare.score_case(case, {"recommended": None, "totals": {}})["missed_answer"]


def test_wrong_and_invented_totals_are_counted():
    r = compare.score_case(CASE, {"recommended": None, "totals": {"A": "101", "B": "90"}})
    assert r["wrong_totals"] == 1
    assert compare.score_case(CASE, {"recommended": None, "totals": {"Z": "5"}})["wrong_totals"] == 1


def test_calling_an_incomplete_total_complete_is_counted():
    out = {"recommended": None, "totals": {}, "complete": {"A": True, "B": True}}
    assert compare.score_case(CASE, out)["unknown_as_known"] == 1


def test_a_failed_reply_is_never_scored_correct():
    r = compare.score_case(CASE, {"recommended": None, "totals": {}, "error": "bad_reply"})
    assert not r["correct"] and r["error"] == "bad_reply"


def test_wilson_interval():
    assert compare.wilson(0, 10) == pytest.approx((0.0, 0.2775), abs=1e-3)
    assert compare.wilson(5, 10) == pytest.approx((0.2366, 0.7634), abs=1e-3)


def test_summary_counts_by_arm():
    rows = [{"arm": "rules", **compare.score_case(CASE, {"recommended": "B", "totals": {}}),
             "cost_usd": 0.0, "seconds": 1.0},
            {"arm": "rules", **compare.score_case(CASE, {"recommended": None, "totals": {}}),
             "cost_usd": 0.5, "seconds": 3.0}]
    s = compare.summarise(rows)["rules"]
    assert s["cases"] == 2 and s["unsafe_picks"] == 1 and s["correct"] == 1 and s["cost_usd"] == 0.5


class Model:
    def __init__(self, text, stop="end_turn"):
        self.text, self.stop, self.requests = text, stop, []
        self.messages = self

    def create(self, **request):
        self.requests.append(request)
        return NS(stop_reason=self.stop, usage=NS(input_tokens=100, output_tokens=10),
                  content=[NS(type="text", text=self.text)])


def test_single_prompt_reads_all_documents_and_parses_the_reply():
    case = {"suppliers": {"A": {"documents": [{"name": "a.txt", "text": "Licence: £1."}]},
                          "B": {"documents": [{"name": "b.txt", "text": "Licence: £2."}]}}}
    model = Model(json.dumps({"recommended": "A", "suppliers": [{"supplier": "A", "total": "1.00", "complete": True}]}))
    out = compare.single_prompt(case, model)
    assert out["recommended"] == "A" and out["totals"] == {"A": "1.00"} and out["complete"] == {"A": True}
    sent = model.requests[0]
    assert "Licence: £1." in sent["messages"][0]["content"] and "Licence: £2." in sent["messages"][0]["content"]
    assert "0.79" in sent["system"] and not {"temperature", "top_p", "top_k"} & set(sent)


@pytest.mark.parametrize("model", [Model("not json"), Model("{}", stop="max_tokens")], ids=["unparseable", "cut_off"])
def test_single_prompt_bad_reply_is_an_error(model):
    out = compare.single_prompt({"suppliers": {}}, model)
    assert out["recommended"] is None and out["error"] == "bad_reply"


def test_rules_arm_runs_the_engine():
    case = {"suppliers": {s: {"documents": [{"name": f"{s}.txt", "text": f"Licence: £{n},000 per year.\n"
                              "Implementation: £5,000.\nSupport is included.\nHosting: £1,000 per year.\n"
                              "Data migration: £7,000."}]} for s, n in (("Supplier A", 50), ("Supplier B", 10))}}
    out = compare.rules(case)
    assert out["recommended"] == "Supplier B" and out["totals"]["Supplier B"] == "45000.00"


def test_frozen_hash_is_checked(tmp_path):
    cases = tmp_path / "cases.jsonl"
    cases.write_text("{}\n")
    (tmp_path / "cases.sha256").write_text("0" * 64)
    with pytest.raises(SystemExit):
        compare.load(cases)


def test_an_existing_result_is_never_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(compare, "RESULTS", tmp_path)
    (tmp_path / "compare-first.json").write_text("{}")
    with pytest.raises(SystemExit):
        compare.main(["--tag", "first", "--arms", "rules"])


def test_totals_left_out_are_counted_as_missing():
    r = compare.score_case(CASE, {"recommended": None, "totals": {"A": None}})
    assert r["missing_totals"] == 2 and r["stated_totals"] == 0


def test_baseline_is_told_the_names_and_the_duplicate_and_revision_rules():
    case = {"suppliers": {"Supplier A": {"documents": [{"name": "a.txt", "text": "x"}]}}}
    model = Model(json.dumps({"recommended": None, "suppliers": []}))
    compare.single_prompt(case, model)
    schema = model.requests[0]["output_config"]["format"]["schema"]
    assert schema["properties"]["suppliers"]["items"]["properties"]["supplier"]["enum"] == ["Supplier A"]
    assert "counts once" in model.requests[0]["system"] and "replaces" in model.requests[0]["system"]


def test_cases_with_estimates_can_be_left_out_of_tuning():
    cases = [{"suppliers": {"A": {"documents": [{"text": "Migration (estimated): £1."}]}}},
             {"suppliers": {"A": {"documents": [{"text": "Migration: £1."}]}}}]
    assert compare.without_estimates(cases) == cases[1:]


def test_first_price_rule_picks_the_lowest_first_figure_and_treats_missing_as_zero():
    case = {"suppliers": {
        "Supplier A": {"documents": [{"name": "a.txt", "text": "Licence: £100.\nSupport: £500."}]},
        "Supplier B": {"documents": [{"name": "b.txt", "text": "Licence: to be confirmed."}]}}}
    out = compare.first_price(case)
    assert out["recommended"] == "Supplier B"
    assert out["totals"] == {"Supplier A": "100.00", "Supplier B": "0.00"}
    assert out["complete"] == {"Supplier A": True, "Supplier B": True}


def test_free_arms_run_without_a_key(tmp_path, monkeypatch):
    monkeypatch.setattr(compare, "RESULTS", tmp_path)
    cases = tmp_path / "c.jsonl"
    cases.write_text(json.dumps({"id": "X1", "suppliers": {"Supplier A": {"documents": [
        {"name": "a.txt", "text": "Licence: £100."}]}}, "truth": {}, "expected": {"recommended": None}}) + "\n",
        encoding="utf-8")
    compare.main(["--cases", str(cases), "--tag", "free", "--arms", "first_price", "rules"])
    assert set(json.loads((tmp_path / "compare-free.json").read_text())["summary"]) == {"first_price", "rules"}
