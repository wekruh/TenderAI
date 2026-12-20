import unittest

from app.stage12_kb import DocumentKB, facts


class DocumentKBTests(unittest.TestCase):
    def setUp(self):
        self.kb = DocumentKB()
        self.kb.ingest("doc", ["1. Financial capacity\n\nThe tenderer must have £500,000 turnover.\n\nUnless exempt, evidence is required.",
                               "2. Dates\n\nDeadline 12 January 2027."],
                       procedure_id="proc", lot_id="lot", version="v1")

    def tearDown(self):
        self.kb.close()

    def test_retrieval_provenance(self):
        result = self.kb.retrieve("minimum turnover", "doc")[0]
        self.assertEqual(result["page"], 1)
        self.assertEqual(result["lot_id"], "lot")
        self.assertEqual(result["review_status"], "unreviewed")
        self.assertTrue(result["sha256"])
        self.assertIn("Unless", result["next_text"])

    def test_scope_isolation(self):
        self.assertEqual(self.kb.retrieve("turnover", "doc", lot_id="other"), [])
        self.assertEqual(self.kb.retrieve("turnover", "other"), [])

    def test_replace(self):
        self.kb.ingest("doc", ["Replacement text"])
        self.assertEqual(self.kb.retrieve("turnover", "doc"), [])

    def test_typed_facts(self):
        kinds = {fact["type"] for fact in facts("Must pay £500 on 12 January 2027 for 3 months")}
        self.assertEqual(kinds, {"money", "date", "duration", "eligibility"})

    def test_table_nullable(self):
        self.kb.ingest("table", ["Description     Quantity     Frequency     Price\nGrass           7            Monthly       "])
        rows = self.kb.table_rows("table")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["quantity"], "7")
        self.assertIsNone(rows[0]["price"])


if __name__ == "__main__":
    unittest.main()
