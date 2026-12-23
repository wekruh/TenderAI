import unittest

from app.stage6_verify import verify_answer


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.evidence = [
            dict(id="E1", document_id="doc", page=1, procedure_id="p",
                 lot_id="a", version="1", text="The minimum turnover is EUR 12 million."),
            dict(id="E2", document_id="doc", page=2, procedure_id="p",
                 lot_id="a", version="1", text="The contract duration is 48 months."),
        ]

    def test_bind_original(self):
        result = verify_answer("The contract duration is 48 months. [E2]", self.evidence, "E2")
        self.assertTrue(result["accepted"])
        self.assertEqual(result["sources"][0]["page"], 2)
        self.assertEqual(result["sources"][0]["quote"], self.evidence[1]["text"])

    def test_reject_number_unit(self):
        for answer in ("The contract duration is 52 months.", "The contract duration is 48 years."):
            self.assertFalse(verify_answer(answer, self.evidence, "E2")["accepted"])

    def test_fallback_scoped(self):
        result = verify_answer("The contract duration is 48 months.", self.evidence, "E1")
        self.assertTrue(result["accepted"])
        self.assertEqual(result["sources"][0]["id"], "E2")
        self.evidence[1]["lot_id"] = "b"
        self.assertFalse(verify_answer("The contract duration is 48 months.", self.evidence, "E1")["accepted"])

    def test_unknown_scope(self):
        for item in self.evidence:
            item.pop("procedure_id")
        self.assertFalse(verify_answer("The contract duration is 48 months.", self.evidence)["accepted"])
        self.assertFalse(verify_answer("", self.evidence)["accepted"])

    def test_preserve_requested_source_and_context(self):
        self.evidence.append(dict(self.evidence[1], id="E3", text="The contract duration is 48 months. The takeover period is separate."))
        result = verify_answer("The contract duration is 48 months.", self.evidence, "E2")
        self.assertEqual(result["sources"][0]["id"], "E2")
        self.assertEqual(result["sources"][0]["context"], self.evidence[1]["text"])


if __name__ == "__main__":
    unittest.main()
