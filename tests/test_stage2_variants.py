import unittest
from unittest.mock import patch

from app.stage2_variants import generate_variant, verified_candidates


class Stage2VariantTests(unittest.TestCase):
    def setUp(self):
        self.hits = [{"document_id": "doc", "page": 2,
                      "text": "The supplier must provide a financial guarantee."}]
        self.names = {"doc": "Document"}
        self.candidate = {"document": "Document", "page": 2,
                          "text": self.hits[0]["text"]}

    def test_reject_fabricated_or_wrong_page(self):
        bad = [dict(self.candidate, page=3), dict(self.candidate, text="Invented source quotation.")]
        self.assertEqual(verified_candidates(bad, self.hits, self.names), [])

    def test_deduplicate(self):
        self.assertEqual(len(verified_candidates([self.candidate] * 2, self.hits, self.names)), 1)

    @patch("app.stage2_variants.selection_passages")
    @patch("app.stage2_variants.source_windows", return_value=[])
    @patch("app.stage2_variants.select_source_answer")
    def test_fallback_preserves_attribution(self, select, windows, passages):
        passages.return_value = [self.candidate]
        select.return_value = ("A", self.candidate)
        answer = generate_variant(None, "What guarantee?", self.hits, "fallback", self.names)
        self.assertFalse(answer["unsupported"])
        self.assertTrue(answer["trace"]["fallback_used"])
        self.assertEqual(answer["valid_citations"], [("Document", 2)])

    @patch("app.stage2_variants.selection_passages", return_value=[])
    def test_no_evidence_abstains(self, passages):
        answer = generate_variant(None, "Question?", self.hits, "context", self.names)
        self.assertTrue(answer["insufficient"])

    def test_unknown_variant(self):
        with self.assertRaises(ValueError):
            generate_variant(None, "", [], "unknown", {})


if __name__ == "__main__":
    unittest.main()
