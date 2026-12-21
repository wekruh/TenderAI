import unittest
from unittest.mock import patch

from app.stage16_verify import verify


class VerifyTests(unittest.TestCase):
    def test_estimate_cannot_answer_actual_question(self):
        result = verify("What was the actual value?", {"answer": "Estimated value £120"}, [], {})
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["guard_reason"], "estimate_for_actual")

    def setUp(self):
        self.item = dict(document_id="doc", procedure_id="proc", lot_id=None,
                         version="source", page=2,
                         text="Total value (estimated)\n£100 excluding VAT\n£120 including VAT")
        self.source = {k: self.item[k] for k in
                       ("document_id", "procedure_id", "lot_id", "version", "page")}
        self.source["quote"] = self.item["text"]
        self.canonical = {"answer": "£100 excluding VAT £120 including VAT",
                          "sources": [self.source]}

    @patch("app.stage16_verify.select")
    @patch("app.stage16_verify.scoped_evidence")
    def test_repairs_missing_citation_for_canonical_value(self, scope, select):
        scope.return_value = [self.item]
        select.return_value = self.canonical
        result = verify("What is the estimated total value?", {"answer": self.canonical["answer"]}, [], {})
        self.assertEqual(result["sources"], [self.source])
        self.assertEqual(result["status"], "answered")

    @patch("app.stage16_verify.select")
    @patch("app.stage16_verify.scoped_evidence")
    def test_swapped_vat_and_incomplete_value_rejected(self, scope, select):
        scope.return_value = [self.item]
        select.return_value = self.canonical
        for value in ("£120 excluding VAT £100 including VAT", "£100 excluding VAT"):
            result = verify("What is the estimated total value including and excluding VAT?",
                            {"answer": value}, [], {})
            self.assertEqual(result["status"], "abstain")

    @patch("app.stage16_verify.select")
    @patch("app.stage16_verify.scoped_evidence")
    def test_fabricated_or_wrong_scope_quote_rejected(self, scope, select):
        scope.return_value = [self.item]
        select.return_value = {"answer": "£999", "sources": [
            dict(self.source, document_id="other", quote="£999")]}
        self.assertEqual(verify("What is the total value?", {"answer": "£999"}, [], {})["status"], "abstain")

    @patch("app.stage16_verify.select")
    @patch("app.stage16_verify.scoped_evidence")
    def test_polarity_and_missing_list_item_rejected(self, scope, select):
        scope.return_value = [dict(self.item, text="Updates are provided free of charge.\nReturn E1 and E2 and F.")]
        select.return_value = None
        for question, answer in [
            ("Were updates charged?", "Yes, updates were free of charge."),
            ("Which documents must be returned?", "Return E1 and E2"),
        ]:
            self.assertEqual(verify(question, {"answer": answer}, [], {})["status"], "abstain")

    @patch("app.stage16_verify.select")
    @patch("app.stage16_verify.scoped_evidence")
    def test_exact_simple_sentence(self, scope, select):
        scope.return_value = [dict(self.item, text="The catering service is fully managed.")]
        select.return_value = None
        result = verify("What catering service is required?",
                        {"answer": "The catering service is fully managed."}, [], {})
        self.assertEqual(result["status"], "answered")

    @patch("app.stage16_verify.scoped_evidence")
    def test_unknown_scope_abstains(self, scope):
        scope.return_value = []
        self.assertEqual(verify("What is the value?", {"answer": "100"}, [], {})["status"], "abstain")


if __name__ == "__main__":
    unittest.main()
