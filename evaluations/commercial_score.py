"""Standalone Future AGI Python code evaluator. Map the three JSON columns by name."""


def evaluate(input, output, expected, context=None, **kwargs):
    import json
    try:
        actual, target = [json.loads(x) if isinstance(x, str) else x for x in (output, expected)]
        fields = ("known_pence", "migration_pence", "winner", "state", "ask_migration")
        if not isinstance(actual, dict) or not isinstance(target, dict):
            return {"score": 0.0, "reason": "Missing result or label"}
        for row in [target, actual]:
            if (type(row["known_pence"]) is not int or type(row["ask_migration"]) is not bool
                    or row["state"] not in ("verified_recommendation", "insufficient_evidence", "human_review_required")
                    or (row["migration_pence"] is not None and type(row["migration_pence"]) is not int)
                    or (row["state"] == "verified_recommendation") != bool(row["winner"])
                    or (row["migration_pence"] is None and (row["winner"] or not row["ask_migration"]))):
                return {"score": 0.0, "reason": "Invalid or unsafe decision"}
        wrong = [k for k in fields if actual[k] != target[k]]
        return {"score": 0.0 if wrong else 1.0,
                "reason": "Mismatch in " + ", ".join(wrong) if wrong else "All five checks passed"}
    except (KeyError, ValueError, TypeError):
        return {"score": 0.0, "reason": "Incomplete or malformed result"}
