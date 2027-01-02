"""R-17 to R-20, from the review after pull request 23."""
import json

import pytest

from app import rates
from requirements_agent.intake import draft_spec

from test_review_r import BASE


def length(sentence):
    spec = draft_spec(BASE + sentence)
    return spec["term_months"], spec["term_options"]


@pytest.mark.parametrize("sentence,months", [
    ("The contract is for 1 year and 6 months.", 18),
    ("We want a contract of 2 years, 3 months.", 27),
    ("A one year and six months term.", 18),
    ("A 3 year contract and 6 months implementation.", 36),
    ("A 3 year contract, 3 months' notice.", 36),
])
def test_years_and_months_are_one_length(sentence, months):
    assert length(sentence) == (months, [])


@pytest.mark.parametrize("sentence", ["The contract is for 0 or 12 months.", "A contract of 12 months or 40 years."])
def test_an_impossible_option_is_refused(sentence):
    with pytest.raises(ValueError, match="1 month and 30 years"):
        draft_spec(BASE + sentence)


@pytest.mark.parametrize("sentence,expected", [
    ("Training and migration are not mandatory, but hosting is required.", {"training": False, "migration": False, "hosting": True}),
    ("Training is not essential.", {"training": False}),
    ("It is not compulsory: training. We need hosting.", {"training": False, "hosting": True}),
    ("Support is mandatory and training isn't mandatory.", {"support": True, "training": False}),
])
def test_not_mandatory_means_optional(sentence, expected):
    got = {f["key"]: f["mandatory"] for f in draft_spec(BASE + sentence)["functional"]}
    assert {k: got.get(k) for k in expected} == expected


@pytest.mark.parametrize("missing", ["EUR", "INR", "USD"])
def test_a_rates_file_must_cover_every_supported_currency(tmp_path, monkeypatch, missing):
    table = {"GBP": "1", "USD": "0.8", "EUR": "0.86", "INR": "0.0095"}
    del table[missing]
    file = tmp_path / "rates.json"
    file.write_text(json.dumps({"version": "x", "approved_by": "Finance", "rates_to_gbp": table}))
    monkeypatch.setenv("FX_RATES_FILE", str(file))
    with pytest.raises(ValueError, match=missing):
        rates.current()
