import unittest

from app.stage7_context import bind_context


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.e = {"id": "E1", "document_id": "doc", "page": 2,
                  "procedure_id": "p", "lot_id": "1", "version": "v1",
                  "text": "The contract duration is 48 months.",
                  "heading": "Contract duration"}

    def test_preserves_text(self):
        result = bind_context("The contract duration is 48 months.", [self.e], "E1")
        self.assertTrue(result["accepted"])
        self.assertEqual(result["sources"][0]["context"], self.e["text"])
        self.assertEqual(result["sources"][0]["version"], "v1")
        self.assertEqual(result["sources"][0]["context_parts"][0]["text"], "Contract duration")

    def test_reject_wrong_id(self):
        self.assertFalse(bind_context("The contract duration is 48 months.", [self.e], "E2")["accepted"])

    def test_reject_wrong_number(self):
        self.assertFalse(bind_context("The contract duration is 52 months.", [self.e], "E1")["accepted"])

    def test_reject_ambiguous_id(self):
        self.assertFalse(bind_context("The contract duration is 48 months.", [self.e, self.e], "E1")["accepted"])

    def test_no_cross_scope_context(self):
        self.e.update(context_text="Different lot", context_lot_id="2", context_page=2)
        result = bind_context("The contract duration is 48 months.", [self.e], "E1")
        self.assertEqual(len(result["sources"][0]["context_parts"]), 1)
