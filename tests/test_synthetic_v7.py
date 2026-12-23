import json
import tempfile
import unittest
from pathlib import Path

from finetune.diagnostic_v7 import build as diagnostic
from finetune.schema import validate_target
from finetune.synthetic_v7 import build as training
from scripts.audit_synthetic_v7 import audit, norm
from scripts.recover_draft_context import recover


class SyntheticV7Tests(unittest.TestCase):
    def test_training_groups_and_schema(self):
        rows = training()
        report = audit(rows, [])
        self.assertEqual(report["rows"], 700)
        self.assertEqual(report["errors"], {})
        self.assertEqual(rows, training())

    def test_prior_overlap_detected(self):
        rows = training()
        report = audit(rows, rows[:1])
        self.assertGreater(report["errors"]["duplicate_or_prior_overlap"], 0)

    def test_diagnostic_is_separate(self):
        rows = diagnostic()
        self.assertEqual(len(rows), 48)
        self.assertEqual(len({r["metadata"]["contrast_id"] for r in rows}), 24)
        self.assertTrue(all(r["metadata"]["split"] == "diagnostic_holdout" for r in rows))
        self.assertTrue(all(not validate_target(json.loads(r["messages"][-1]["content"])) for r in rows))
        texts = lambda rs: {norm(r["messages"][1]["content"]) for r in rs}
        self.assertEqual(len(texts(rows)), 48)
        self.assertFalse(texts(rows) & texts(training()))

    def test_recovery_rejects_changed_source(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "source.pdf"
            path.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                recover([dict(document_path=str(path), sha256="0" * 64, page=1, excerpt="test")])


if __name__ == "__main__":
    unittest.main()
