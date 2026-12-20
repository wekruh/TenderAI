import unittest

from app.stage10_hybrid import combine_answer, route_question


class HybridTests(unittest.TestCase):
    def setUp(self):
        self.row = {"document_id": "doc", "procedure_id": "p", "page": 3,
                    "description": "grass cutting", "quantity": "7",
                    "frequency": "monthly", "price": None, "text": "grass cutting 7 monthly"}
        self.evidence = [{"id": "E1", "document_id": "doc", "procedure_id": "p",
                          "page": 3, "text": "The contract duration is 48 months."}]

    def test_table_values_and_provenance(self):
        result = combine_answer("How many grass cutting operations?", [self.row])
        self.assertEqual(result["route"], "table")
        self.assertEqual(result["values"], {"quantity": "7"})
        self.assertEqual(result["sources"][0]["page"], 3)

    def test_missing_price_never_generated(self):
        result = combine_answer("What is the grass cutting price?", [self.row],
                                "The price is 7", self.evidence, "E1")
        self.assertEqual(result["status"], "abstain")
        self.assertEqual(result["reason"], "missing_field")

    def test_text_requires_cited_source(self):
        result = combine_answer("What is the contract duration?", [], "The contract duration is 48 months.",
                                self.evidence, "E1")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["sources"][0]["id"], "E1")

    def test_scope_is_enforced(self):
        result = combine_answer("What is the contract duration?", [], "The contract duration is 48 months.",
                                self.evidence, "E1", document_id="other")
        self.assertEqual(result["status"], "abstain")

    def test_ambiguous_row(self):
        result = route_question("How many grass cutting operations?", [self.row, dict(self.row)])
        self.assertEqual(result["reason"], "ambiguous_row")

    def test_unsupported_number(self):
        result = combine_answer("What is the contract duration?", [], "The contract duration is 52 months.",
                                self.evidence, "E1")
        self.assertEqual(result["status"], "abstain")


if __name__ == "__main__":
    unittest.main()
