import json
import tempfile
import unittest
from pathlib import Path

from scripts.compare_real_extraction import (
    compare, error_tags, load_predictions, load_references,
)


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name) / "data.jsonl"
        self.pred = Path(self.tmp.name) / "pred.jsonl"
        self.target = {"type": "certification", "scope": "company", "mandatory": "mandatory",
                       "expression": {"op": "contains", "field": "certifications", "value": "ISO 27001"}}
        self.row = {
            "metadata": {"id": "a", "origin": "real_document", "procedure": "P",
                         "document": "D", "page": 1, "review": {"status": "human_verified"}},
            "messages": [{"role": "assistant", "content": json.dumps(self.target)}],
        }
        self.data.write_text(json.dumps(self.row) + "\n")
        self.output = {"index": 0, "id": "a", "procedure": "P", "document": "D", "page": 1,
                       "reference": self.target, "model": "v4", "raw_output": json.dumps(self.target),
                       "score": {"exact": False}}
        self.pred.write_text(json.dumps(self.output) + "\n")

    def test_recomputes_scores_and_matches_references(self):
        refs = load_references(self.data)
        scores = load_predictions(self.pred, "v4", refs)
        result = compare(refs, scores, scores)
        self.assertTrue(scores["a"]["exact"])
        self.assertEqual(result["candidate"]["exact"], 1)
        self.assertEqual(result["delta"]["core_f1"], 0)

    def test_rejects_mismatched_provenance_and_duplicates(self):
        refs = load_references(self.data)
        self.output["page"] = 2
        self.pred.write_text(json.dumps(self.output))
        with self.assertRaisesRegex(ValueError, "page"):
            load_predictions(self.pred, "v4", refs)
        self.output["page"] = 1
        self.pred.write_text((json.dumps(self.output) + "\n") * 2)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            load_predictions(self.pred, "v4", refs)

    def test_rejects_unreviewed_and_incomplete(self):
        self.row["metadata"]["review"]["status"] = "draft"
        self.data.write_text(json.dumps(self.row))
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            load_references(self.data)
        self.row["metadata"]["review"]["status"] = "human_verified"
        self.data.write_text(json.dumps(self.row))
        self.pred.write_text("")
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            load_predictions(self.pred, "v4", load_references(self.data))

    def test_invalid_output_is_scored_as_failure(self):
        refs = load_references(self.data)
        self.output["raw_output"] = "not JSON"
        self.pred.write_text(json.dumps(self.output))
        score = load_predictions(self.pred, "v4", refs)["a"]
        self.assertIn("json_valid", error_tags(score))
        self.assertIn("missing_core", error_tags(score))


if __name__ == "__main__":
    unittest.main()
