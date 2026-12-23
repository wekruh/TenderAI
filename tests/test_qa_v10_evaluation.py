import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from finetune.qa_v10_evaluation import (
    assert_disjoint, evaluate_case, phase4_gate, source_names, summarize_grades,
    validate_questions,
)
from core.generation import answer


class EvaluationTests(unittest.TestCase):
    def test_source_hash_and_split_guards(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "source.pdf"
            file.write_bytes(b"fixture")
            q = {"id": "one", "file": str(file), "sha256": hashlib.sha256(b"fixture").hexdigest(),
                 "procedure": "EU/OP/1"}
            self.assertEqual(validate_questions([q]), {"one"})
            with self.assertRaises(ValueError):
                validate_questions([q, q])
            with self.assertRaises(ValueError):
                assert_disjoint([q], [{"procedure": "eu-op-1", "sha256": "different"}])
            with self.assertRaises(ValueError):
                assert_disjoint([q], [{"procedure": "other", "sha256": q["sha256"]}])
            file.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                validate_questions([q])

    def test_names_restored_after_failure(self):
        original = answer.document_names
        with self.assertRaises(RuntimeError):
            with source_names({"sha": "doc"}):
                self.assertEqual(answer.document_names(), {"sha": "doc"})
                raise RuntimeError()
        self.assertIs(answer.document_names, original)

    def test_cached_retrieval_and_source_scope(self):
        q = {"id": "one", "question": "What is the limit?", "sha256": "sha"}
        hits = [{"document_id": "sha", "page": 2}]
        baseline = {"id": "one", "retrieved": hits, "answer": "source"}
        stub = {"insufficient": True}
        with patch("finetune.qa_v10_evaluation.generate_b", return_value=stub), \
             patch("finetune.qa_v10_evaluation.verify_b", return_value=stub):
            result = evaluate_case(q, hits, None, None, None, {}, baseline)
            self.assertEqual(result["C_plus_origin"], "cached_document_and_page")
            with self.assertRaises(ValueError):
                evaluate_case(q, [{"document_id": "other", "page": 2}], None, None, None, {}, baseline)
            with self.assertRaises(ValueError):
                evaluate_case(q, [{"document_id": "sha", "page": 3}], None, None, None, {}, baseline)

    def test_grade_gate_requires_complete_paired_ids(self):
        ids = [str(i) for i in range(30)]
        def grades(n):
            return [{"id": i, "grade": "complete" if int(i) < n else "abstain",
                     "reason": "source comparison"} for i in ids]
        hits = dict.fromkeys(ids, True)
        self.assertTrue(phase4_gate(grades(27), grades(24), ids, hits)["passed"])
        self.assertFalse(phase4_gate(grades(26), grades(24), ids, hits)["passed"])
        with self.assertRaises(ValueError):
            summarize_grades(grades(27)[:-1], ids)
        with self.assertRaises(ValueError):
            phase4_gate(grades(27), grades(24), ids, {})


if __name__ == "__main__":
    unittest.main()
