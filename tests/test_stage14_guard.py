import unittest

from app.stage14_guard import refine


class GuardTests(unittest.TestCase):
    def test_recover_explicit_field(self):
        e = [{"text": "Contract locations\nLondon\nProcedure type\nOpen competition",
              "document_id": "doc", "procedure_id": "proc", "page": 3}]
        r = refine("What contract location is listed?",
                   {"answer": "Insufficient evidence", "status": "abstain"}, e)
        self.assertEqual(r["answer"], "London")
        self.assertEqual(r["sources"][0]["page"], 3)

    def test_ambiguous_fields(self):
        e = [{"text": "Contract locations\nLondon", "page": 1, "document_id": "a"},
             {"text": "Contract locations\nYork", "page": 2, "document_id": "b"}]
        r = {"answer": "", "status": "abstain"}
        self.assertEqual(refine("What contract location is listed?", r, e), r)

    def test_vat_mismatch(self):
        r = {"answer": "£900,000 including VAT", "sources": [{"quote": "£900,000 excluding VAT"}]}
        self.assertEqual(refine("What value including VAT?", r)["status"], "abstain")

    def test_vat_supported(self):
        r = {"answer": "£1,080,000 including VAT", "sources": [{"quote": "£1,080,000 including VAT"}]}
        self.assertEqual(refine("What value including VAT?", r), r)

    def test_estimated_actual(self):
        r = {"answer": "Estimated completion is May", "sources": []}
        self.assertEqual(refine("What was the actual completion date?", r)["status"], "abstain")

    def test_filename(self):
        self.assertEqual(refine("What location?", {"answer": "Location Plan.pdf"})["status"], "abstain")

    def test_baseline_untouched(self):
        r = {"route": "cplus", "answer": "Example.pdf"}
        self.assertEqual(refine("What location?", r), r)
