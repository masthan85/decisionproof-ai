"""Real mixed-format demonstration. No web app, model or provider required."""
import io
import json
from decimal import Decimal
from pathlib import Path
import unittest
from docx import Document
from app.orchestrator import DocInput, run
from evidence_engine.readers import read_document

ROOT = Path(__file__).resolve().parents[2] / "demo/suppliers"


def demo(clause=None, reply=False):
    manifest = json.loads((ROOT / "manifest.json").read_text())
    docs = []
    for supplier, names in manifest.items():
        for name in names:
            data = (ROOT / name).read_bytes()
            if supplier == "Supplier D" and not reply and clause:
                doc = Document(io.BytesIO(data))
                p = next(p for p in doc.paragraphs if p.text.startswith("Migration:"))
                p.text = "Migration: " + clause
                buf = io.BytesIO()
                doc.save(buf)
                data = buf.getvalue()
            docs.append(DocInput(name, name, supplier, 1, read_document(name, data).spans))
    if reply:
        text = ("Migration: " + clause).encode()
        docs.append(DocInput("reply", "reply.txt", "Supplier D", 2,
                             read_document("reply.txt", text).spans, context_categories=["migration"]))
    return run(docs, list(manifest), firm_only=True)


class PricingReview(unittest.TestCase):
    def test_unresolved(self):
        for phrase in ("estimated at £3,000", "£3,000 per office", "£3,000 per database", "£3,000 for each location",
                       "£3,000 per 100 records", "£3,000 per consultant day", "£3,000 (first phase only)",
                       "3 x £3,000", "£3,000. Extras apply.", "£3,000\nPrice is per office",
                       "£3,000\nApplies separately to every country.", "£3,000 per office for 3 sites"):
            for reply in (False, True):
                with self.subTest(phrase=phrase, reply=reply):
                    result = demo(phrase, reply)
                    self.assertIsNone(result.decision.recommended)
                    self.assertIn("migration", result.costs["Supplier D"].unknowns)

    def test_complete(self):
        for reply in (False, True):
            for phrase, total, winner in (
                ("£3,000 per office for 3 offices", "154000", "Supplier A"),
                ("£4,999.99", "149999.99", "Supplier D"), ("£5,000", "150000", None),
                ("£5,000.01", "150000.01", "Supplier A")):
                with self.subTest(phrase=phrase, reply=reply):
                    result = demo(phrase, reply)
                    self.assertEqual(result.costs["Supplier D"].known_total, Decimal(total))
                    self.assertEqual(result.decision.recommended, winner)


if __name__ == "__main__":
    unittest.main()
