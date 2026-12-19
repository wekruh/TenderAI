import json
import unittest

from core.generation.experimental_verify import generate_b, validate_draft, verify_b


class StubModel:
    def __init__(self, *responses):
        self.responses = iter(responses)
        self.calls = []

    def chat(self, messages, **kwargs):
        self.calls.append((messages, kwargs))
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.quote = "The contractor must submit the safety plan within 5 working days."
        self.hits = [{"document_id": "sha", "page": 2, "context": self.quote}]
        self.names = {"sha": "Tender"}
        self.question = "When must the contractor submit the safety plan?"
        self.pages = {("Tender", 2): self.quote}
        self.data = {"answer": "Within 5 working days.",
                     "excerpts": [{"document": "Tender", "page": 2, "quote": self.quote}]}

    def test_grounded_draft_and_verification(self):
        model = StubModel(json.dumps(self.data), '{"verdict":"supported"}')
        b = generate_b(model, self.question, self.hits, self.names)
        self.assertFalse(b["insufficient"])
        c = verify_b(model, self.question, self.hits, b, self.names)
        self.assertEqual(c["answer_mode"], "experimental_verified_draft")
        self.assertEqual(c["valid_citations"], [("Tender", 2)])
        self.assertEqual(len(model.calls), 2)
        self.assertTrue(all(not kwargs["adapter"] for _, kwargs in model.calls))

    def test_reject_invented_page_quote_and_number(self):
        for change in ("page", "quote", "answer"):
            with self.subTest(change=change):
                data = json.loads(json.dumps(self.data))
                if change == "answer":
                    data["answer"] = "Within 8 working days."
                elif change == "page":
                    data["excerpts"][0]["page"] = 3
                else:
                    data["excerpts"][0]["quote"] = "The contractor must submit the safety plan within 8 working days."
                self.assertTrue(validate_draft(json.dumps(data), self.question, self.pages)["insufficient"])

    def test_reject_partial_quote_and_bad_json(self):
        data = json.loads(json.dumps(self.data))
        data["excerpts"][0]["quote"] = "submit the safety plan within 5 working days."
        for raw in ("not JSON", "{}", json.dumps(data)):
            self.assertTrue(validate_draft(raw, self.question, self.pages)["insufficient"])

    def test_verifier_rejects_and_fails_closed(self):
        b = validate_draft(json.dumps(self.data), self.question, self.pages)
        for response in ('{"verdict":"unsupported"}', '{"verdict":"insufficient"}',
                         '{"verdict":"supported","extra":true}', "yes", RuntimeError("failed")):
            with self.subTest(response=response):
                c = verify_b(StubModel(response), self.question, self.hits, b, self.names)
                self.assertTrue(c["insufficient"])

    def test_changed_evidence_cannot_be_verified(self):
        b = validate_draft(json.dumps(self.data), self.question, self.pages)
        hits = [{"document_id": "sha", "page": 2, "context": "Other source content."}]
        model = StubModel()
        self.assertTrue(verify_b(model, self.question, hits, b, self.names)["insufficient"])
        self.assertEqual(model.calls, [])

    def test_no_evidence_or_generation_failure(self):
        self.assertTrue(generate_b(StubModel(), self.question, [], self.names)["insufficient"])
        self.assertTrue(generate_b(StubModel(RuntimeError()), self.question, self.hits, self.names)["insufficient"])


if __name__ == "__main__":
    unittest.main()
