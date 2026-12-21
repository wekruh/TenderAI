import importlib.util
import unittest
from unittest.mock import patch

from app.stage17_intent import route, rule_route


class IntentTests(unittest.TestCase):
    def test_rule_fields_and_qualifiers(self):
        result = rule_route("What is the estimated contract end date?")
        self.assertEqual(result["intent"], "contract_dates")
        self.assertEqual(result["endpoint"], "end")
        result = rule_route("What is the estimated total contract value including VAT?")
        self.assertEqual(result["intent"], "contract_value")
        self.assertTrue(result["vat"])

    def test_negation_and_role(self):
        for q in ("What bank account number should be used?",
                  "What is the actual contract value?",
                  "What is the contract budget?",
                  "What is the supplier reference number?",
                  "When are enquiry and tender submission deadlines?",
                  "Which procedure is not permitted?",
                  "What is the procurement winning probability?"):
            self.assertIsNone(rule_route(q))
            self.assertIsNone(route(q))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy unavailable")
    def test_semantic_vat_and_role(self):
        result = route("What is the estimated total contract value including VAT?")
        self.assertEqual(result["intent"], "contract_value")
        self.assertTrue(result["vat"])
        self.assertIsNone(route("What is the organisation reference number?"))
        self.assertIsNone(route("What is the supplier reference number?"))

    def test_missing_dependency_abstains(self):
        with patch("app.stage17_intent._space", side_effect=ImportError):
            self.assertIsNone(route("What is the main procurement category?"))
        self.assertIsNotNone(route("What is the main procurement category?", method="rule"))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy unavailable")
    def test_semantic_generic_examples(self):
        for q, intent in (
            ("When must suppliers submit questions?", "enquiry_deadline"),
            ("When are tenders due for submission?", "submission_deadline"),
            ("Which online portal accepts the bids?", "electronic_submission"),
            ("When will the award decision be made?", "award_decision"),
            ("What is the notice identifier?", "notice_identifier"),
        ):
            with self.subTest(q=q):
                result = route(q)
                self.assertIsNotNone(result)
                self.assertEqual(result["intent"], intent)

    def test_unknown_method(self):
        with self.assertRaises(ValueError):
            route("question", method="unknown")


if __name__ == "__main__":
    unittest.main()
