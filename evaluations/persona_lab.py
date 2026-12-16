"""Local synthetic procurement sandbox. Run from the repository root."""
import argparse
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from contextlib import nullcontext
from decimal import Decimal
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
CASES = [
    (None, "145000", None, True),
    ("£3,000 per office", "145000", None, True),
    ("£3,000 per office for 3 offices", "154000", "Supplier A", False),
    ("£3,000", "148000", "Supplier D", False),
    ("£4,999.99", "149999.99", "Supplier D", False),
    ("£5,000", "150000", None, False),
    ("£5,000.01", "150000.01", "Supplier A", False),
    ("£3,000 (first phase only)", "145000", None, True),
]


def offline(path):
    sys.path[:0] = [str(ROOT / "apps/api"), str(ROOT / "tests/python")] + [
        str(p) for d in ("agents", "packages") for p in (ROOT / d).iterdir() if p.is_dir()]
    from app.personas import PEOPLE
    sys.modules["app.tracing"] = SimpleNamespace(
        span=lambda *a, **kw: nullcontext(SimpleNamespace(set_attribute=lambda *a: None)),
        mask=lambda _: "[masked]")
    from test_rate_review import demo
    db = sqlite3.connect(path)
    db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE personas(name TEXT PRIMARY KEY, title TEXT, role TEXT, supplier TEXT);
        CREATE TABLE trials(id INTEGER PRIMARY KEY, actor TEXT REFERENCES personas(name),
          reply TEXT, known_d TEXT, missing INTEGER, winner TEXT, state TEXT, passed INTEGER);
    """)
    db.executemany("INSERT INTO personas VALUES(?,?,?,?)", PEOPLE)
    for clause, total, winner, missing in CASES:
        actor = db.execute("SELECT name FROM personas WHERE role=? AND supplier IS ?",
                           ("supplier", "Supplier D") if clause else ("buyer", None)).fetchone()[0]
        result = demo(clause, reply=bool(clause))
        d = result.costs["Supplier D"]
        unknown = "migration" in d.unknowns
        ok = (d.known_total == Decimal(total) and unknown == missing
              and result.costs["Supplier A"].known_total == Decimal("150000")
              and result.decision.recommended == winner
              and (not missing or any(q["ask"] and q["supplier"] == "Supplier D"
                                      and "migration" in q["categories"] for q in result.questions)))
        db.execute("INSERT INTO trials VALUES(NULL,?,?,?,?,?,?,?)",
                   (actor, clause, str(d.known_total), unknown, result.decision.recommended,
                    result.decision.state, ok))
        db.commit()
    db.close()
    db = sqlite3.connect(path)
    for row in db.execute("SELECT * FROM trials ORDER BY id"):
        print(*row, sep=" | ")
    passed = db.execute("SELECT count(*) FROM trials WHERE passed=1").fetchone()[0]
    healthy = db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    db.close()
    if not healthy or passed != len(CASES):
        raise SystemExit(f"{passed}/{len(CASES)} passed, integrity={healthy}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["engine", "api", "test"])
    mode = parser.parse_args().mode
    with tempfile.TemporaryDirectory(prefix="decisionproof-lab-") as folder:
        base = Path(folder).resolve()
        os.environ.update(DATABASE_URL=f"sqlite:///{base}/app.db", UPLOAD_DIR=str(base / "uploads"),
                          DOC_KEYSET_PATH=str(base / "key.json"), DEMO_SIGN_IN="true", LLM_PROVIDER="none")
        for key in ("FI_API_KEY", "FI_SECRET_KEY", "DOC_KEYSET_JSON"):
            os.environ.pop(key, None)
        if mode == "engine":
            offline(base / "trials.db")
        elif mode == "test":
            import subprocess
            sys.exit(subprocess.call([sys.executable, "-m", "pytest", "-q",
                                      str(ROOT / "tests/python/test_personas.py")]))
        else:
            import uvicorn
            sys.path.insert(0, str(ROOT / "apps/api"))
            uvicorn.run("app.api:app", host="127.0.0.1", port=8000)
