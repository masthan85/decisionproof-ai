"""The standalone skill: its checker must refuse anything the source text does not support."""
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).parents[2]
SKILL = ROOT / "skills" / "decisionproof"
CHECK = SKILL / "scripts" / "check_quotes.py"


def run(tmp_path, suppliers, texts, required=("licence", "migration")):
    for name, text in texts.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    spec = tmp_path / "quotes.json"
    spec.write_text(json.dumps({"currency": "GBP", "required": list(required), "suppliers": suppliers}))
    done = subprocess.run([sys.executable, str(CHECK), str(spec)], capture_output=True, text=True)
    return done.returncode, json.loads(done.stdout)


def line(amount, source, quote):
    return {"amount": amount, "source": source, "quote": quote}


A = {"licence": line("120000", "a.txt", "Licence: £120,000"), "migration": line("30000", "a.txt", "Migration: £30,000")}
A_TEXT = "Licence: £120,000\nMigration: £30,000\n"


def test_unknown_cost_is_not_zero_and_gives_the_break_even(tmp_path):
    d = {"licence": line("145000", "d.txt", "Licence: £145,000"), "migration": None}
    code, out = run(tmp_path, {"A": A, "D": d}, {"a.txt": A_TEXT, "d.txt": "Licence: £145,000\nMigration: to be confirmed\n"})
    assert code == 1 and out["verdict"] == "insufficient_evidence" and out["recommended"] is None
    assert out["break_even"] == [{"supplier": "D", "against": "A", "unknown": ["migration"], "wins_only_if_under": "5000"}]


def test_complete_evidence_recommends_the_cheapest(tmp_path):
    d = {"licence": line("145000", "d.txt", "Licence: £145,000"), "migration": line("7500", "d.txt", "Migration: £7,500")}
    code, out = run(tmp_path, {"A": A, "D": d}, {"a.txt": A_TEXT, "d.txt": "Licence: £145,000\nMigration: £7,500\n"})
    assert code == 0 and out["recommended"] == "A" and out["totals"] == {"A": "150000", "D": "152500"}


def test_figures_the_source_does_not_support_are_rejected(tmp_path):
    cases = {
        "invented quote": (line("1000", "b.txt", "Migration: £1,000"), "Migration: to be confirmed"),
        "amount not in quote": (line("900", "b.txt", "Migration: £1,000"), "Migration: £1,000"),
        "range": (line("1000", "b.txt", "Migration: £1,000 to £5,000"), "Migration: £1,000 to £5,000"),
        "estimate": (line("1000", "b.txt", "Migration estimated at £1,000"), "Migration estimated at £1,000"),
        "qualifier outside the quote": (line("1000", "b.txt", "£1,000"), "Migration from £1,000"),
        "unit rate": (line("1000", "b.txt", "Migration: £1,000 per site"), "Migration: £1,000 per site"),
        "other currency": (line("1000", "b.txt", "Migration: $1,000"), "Migration: $1,000"),
        "part of a longer number": (line("1000", "b.txt", "Migration: £1,000"), "Migration: £1,000,000"),
        "outside the folder": (line("1000", "../b.txt", "Migration: £1,000"), "Migration: £1,000"),
    }
    for label, (migration, text) in cases.items():
        b = {"licence": line("1", "l.txt", "Licence: £1"), "migration": migration}
        code, out = run(tmp_path, {"B": b}, {"l.txt": "Licence: £1", "b.txt": text})
        assert code == 1, label
        assert [r["category"] for r in out["rejected"]] == ["migration"], label


def test_a_figure_for_another_cost_is_rejected(tmp_path):
    b = {"licence": line("5", "b.txt", "Licence: £5"), "migration": line("5", "b.txt", "Licence: £5")}
    code, out = run(tmp_path, {"B": b}, {"b.txt": "Licence: £5"})
    assert code == 1 and [r["category"] for r in out["rejected"]] == ["migration"]


def test_included_needs_wording_that_says_so(tmp_path):
    for text, ok in (("Migration is included.", True), ("Migration is not included.", False), ("Migration: ask us.", False)):
        b = {"licence": line("5", "b.txt", "Licence: £5"),
             "migration": {"included": True, "source": "b.txt", "quote": text}}
        code, out = run(tmp_path, {"B": b}, {"b.txt": "Licence: £5\n" + text})
        assert (code == 0) is ok, text


def test_bad_input_exits_two(tmp_path):
    (tmp_path / "q.json").write_text("{}")
    done = subprocess.run([sys.executable, str(CHECK), str(tmp_path / "q.json")], capture_output=True, text=True)
    assert done.returncode == 2


def test_build_packages_the_skill(tmp_path):
    out = tmp_path / "skill.zip"
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_skill.py"), str(out)], check=True)
    assert {"decisionproof/SKILL.md", "decisionproof/LICENSE.txt", "decisionproof/scripts/check_quotes.py"} <= set(
        zipfile.ZipFile(out).namelist())
    assert "://" not in (SKILL / "SKILL.md").read_text(encoding="utf-8")
