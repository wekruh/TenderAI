import json
from pathlib import Path
import tempfile
import unittest

from app.stage19_answer import answer
from app.stage19_index import page_records
from app.stage19_minilm import choose
from app.stage17_intent import _SPECS


class Stage19AnswerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "index.jsonl"
        self.scope = dict(document_id="doc", procedure_id="proc", lot_id=None, version="v")

    def index(self, *pages):
        with self.path.open("w", encoding="utf8") as stream:
            for i, page in enumerate(pages, 1):
                for record in page_records(page, i, self.scope):
                    stream.write(json.dumps(record) + "\n")

    def test_dates_and_conflicting_values(self):
        self.index("Contract dates (estimated)\n1 July 2027 to 30 June 2030")
        q = "What are the estimated contract dates?"
        result = answer(q, self.path, self.scope)
        self.assertEqual(result["answer"], "1 July 2027 to 30 June 2030")
        self.assertIn("Contract dates", result["sources"][0]["quote"])
        self.index("Contract dates (estimated)\n1 July 2027 to 30 June 2030",
                   "Contract dates (estimated)\n1 July 2028 to 30 June 2031")
        self.assertEqual(answer(q, self.path, self.scope)["guard_reason"], "conflicting_values")

    def test_polarity_and_wrong_scope(self):
        self.index("Tenders may be submitted electronically\nNo")
        intent = {"intent": "electronic_submission"}
        result = answer("Are electronic tenders permitted?", self.path, self.scope, intent=intent)
        self.assertEqual(result["answer"], "No, electronic tenders are not permitted.")
        self.assertEqual(answer("Are electronic tenders not permitted?", self.path, self.scope,
                                intent=intent)["status"], "abstain")
        self.assertEqual(answer("Are electronic tenders permitted?", self.path,
                                dict(self.scope, document_id="other"), intent=intent)["status"], "abstain")

    def test_cached_requires_scoped_quote_and_no_conflict(self):
        text = "The school seeks a catering service."
        self.index(text)
        source = dict(self.scope, page=1, quote=text)
        cached = dict(answer=text, sources=[source], status="answered")
        result = answer("What service does the school seek?", self.path, self.scope, cached)
        self.assertTrue(result["inherited_unverified"])
        source["procedure_id"] = "other"
        self.assertEqual(answer("What service does the school seek?", self.path, self.scope, cached)
                         ["status"], "abstain")
        self.assertEqual(answer("What bank account should be used?", self.path, self.scope, cached)
                         ["status"], "abstain")

    def test_null_intent_does_not_use_rules(self):
        self.index("Main procurement category\nServices")
        self.assertEqual(answer("Which main procurement category is specified?", self.path,
                                self.scope, intent=None)["status"], "abstain")

    def test_router_abstains_on_ambiguous_scores(self):
        scores = dict.fromkeys(_SPECS, 0.5)
        self.assertIsNone(choose("What is the contract value?", scores))


if __name__ == "__main__":
    unittest.main()
