"""No provider access. Mock a plan, an interpretation and a fresh challenge."""
from types import SimpleNamespace as NS
from unittest.mock import patch
from contextlib import nullcontext
import json
import sys
import unittest
from app.investigation import investigate


class Review(unittest.TestCase):
    def setUp(self):
        evidence = NS(document_id="doc", document_version=1, gate="passed", quote="Migration £300 per depot")
        line = NS(supplier="D", category="migration", basis="one_time", amount=300,
                  currency="GBP", evidence=evidence, duplicate_of=None, id=2)
        self.a = NS(lines=[line], findings=[], questions=[], decision=NS(state="verified_recommendation", recommended="D"))

    def check(self, responses):
        calls = []
        def complete(system, user, event, purpose):
            calls.append(purpose)
            return json.dumps(responses.pop(0))
        with patch.dict(sys.modules, {"app.tracing": NS(span=lambda *args: nullcontext())}):
            investigate(self.a, 36, 1, complete)
        return calls

    def test_challenger(self):
        calls = self.check([dict(tool="check_scope", index=0), dict(issues=[]),
            dict(issues=[dict(index=0, reason="quantity", quote="Migration £300 per depot")])])
        self.assertEqual(calls[-1], "commercial_challenge")
        self.assertIsNone(self.a.decision.recommended)
        self.assertTrue(self.a.questions[0]["ask"])
        self.assertEqual(self.a.findings[0].code, "model_quantity")

    def test_disagreement(self):
        self.check([dict(tool="compare_versions", index=0),
            dict(issues=[dict(index=0, reason="conflict", quote="Migration £300 per depot")]), dict(issues=[])])
        self.assertIsNone(self.a.decision.recommended)
        self.assertEqual(self.a.findings[0].code, "model_conflict")

    def test_bad_source(self):
        self.check([dict(tool="compare_terms", index=0),
            dict(issues=[dict(index=0, reason="period", quote="invented")])])
        self.assertEqual(self.a.findings[0].code, "model_incomplete")
        self.assertIsNone(self.a.decision.recommended)

    def test_no_promotion(self):
        self.a.decision = NS(state="insufficient_evidence", recommended=None)
        self.check([dict(tool="compare_versions", index=0), dict(issues=[]), dict(issues=[])])
        self.assertEqual(self.a.decision.state, "insufficient_evidence")

    def test_timeout(self):
        def timeout(*args):
            raise TimeoutError()
        investigate(self.a, 36, 1, timeout)
        self.assertIsNone(self.a.decision.recommended)
        self.assertEqual(self.a.findings[0].code, "model_incomplete")

    def test_outage(self):
        self.check([None])
        self.assertIsNone(self.a.decision.recommended)


if __name__ == "__main__":
    unittest.main()
