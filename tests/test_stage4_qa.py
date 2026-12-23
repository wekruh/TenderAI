import json
import unittest

from app.stage4_qa import question_fields, source_blocks, validate_answer, select_answer, generate_stage4


class Stage4Tests(unittest.TestCase):
    def setUp(self):
        self.hits = [{"document_id": "abc", "page": 3, "context": "Minimum turnover is EUR 500 per year."}]
        self.names = {"abc": "Doc"}
        self.blocks = source_blocks(self.hits, self.names)

    def test_fields(self):
        self.assertIn("amount and currency", question_fields("What is the minimum turnover?"))

    def test_fabricated_citation(self):
        raw = json.dumps({"answer": "EUR 500", "citations": [{"document": "Doc", "page": 4, "quote": "Minimum turnover is EUR 500 per year."}]})
        self.assertTrue(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_number_mismatch(self):
        raw = json.dumps({"answer": "EUR 900", "citations": [{"document": "Doc", "page": 3, "quote": "Minimum turnover is EUR 500 per year."}]})
        self.assertTrue(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_valid(self):
        raw = json.dumps({"answer": "EUR 500 per year", "citations": [{"document": "Doc", "page": 3, "quote": "Minimum turnover is EUR 500 per year."}]})
        self.assertFalse(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_text_alias_and_numeric_page(self):
        raw = json.dumps({"answer": "EUR 500", "citations": [{"document": "Doc", "page": "3", "text": "Minimum turnover is EUR 500 per year."}]})
        self.assertFalse(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_conflicting_aliases_rejected(self):
        raw = json.dumps({"answer": "EUR 500", "citations": [{"document": "Doc", "page": "3", "text": "Minimum turnover is EUR 500 per year.", "quote": "Different quotation."}]})
        self.assertTrue(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_invalid_page_types_rejected(self):
        for page in (True, 3.0, "3.0", "3 extra", -3):
            raw = json.dumps({"answer": "EUR 500", "citations": [{"document": "Doc", "page": page, "text": "Minimum turnover is EUR 500 per year."}]})
            self.assertTrue(validate_answer(raw, self.blocks, "What is turnover?", [])["insufficient"])

    def test_no_evidence(self):
        self.assertTrue(generate_stage4(None, "Question?", [], "C", names={})["insufficient"])

    def test_no_supported_selection(self):
        self.assertTrue(select_answer("Question?", {}, {}, self.blocks, [])["insufficient"])


if __name__ == "__main__":
    unittest.main()
