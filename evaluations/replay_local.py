"""Offline replay of synthetic mixed-format decisions. Local recorder only, never a Future AGI export."""
import json
import sys
import time
import types
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path[:0] = [str(ROOT / "apps/api"), str(ROOT / "tests/python")] + [
        str(p) for d in ("agents", "packages") for p in (ROOT / d).iterdir() if p.is_dir()]
    steps = []

    @contextmanager
    def record(name, kind, event=None, **attrs):
        row = {"name": name, "kind": kind, "attributes": attrs}
        steps.append(row)
        start = time.perf_counter()
        try:
            yield types.SimpleNamespace(set_attribute=attrs.__setitem__)
            row["ok"] = True
        except Exception as exc:
            row.update(ok=False, error=type(exc).__name__)
            raise
        finally:
            row["ms"] = round((time.perf_counter() - start) * 1000, 3)

    sys.modules["app.tracing"] = types.SimpleNamespace(span=record, mask=lambda _: "[masked]")
    from test_rate_review import demo
    results = []
    for clause in (None, "£3,000 per office", "£3,000 per office for 3 offices", "£3,000"):
        steps.clear()
        a = demo(clause, reply=clause is not None)
        results.append(dict(clause=clause, state=a.decision.state, recommended=a.decision.recommended,
                            supplier_d_known=str(a.costs["Supplier D"].known_total),
                            unknown=a.costs["Supplier D"].unknowns, steps=list(steps)))
    print(json.dumps({"mode": "offline engine, independent runs, no model or Future AGI",
                      "runs": results}, indent=2))


if __name__ == "__main__":
    main()
