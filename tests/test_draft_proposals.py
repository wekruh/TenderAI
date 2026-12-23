import hashlib
import unittest
from scripts.apply_draft_proposals import apply


class DraftProposalTests(unittest.TestCase):
    def setUp(self):
        self.row = {"id": "a", "excerpt": "source", "review_status": "unreviewed",
                    "training_approved": False,
                    "candidate": {"type": "other", "expression": None}}
        self.proposal = {"id": "a", "excerpt_sha256": hashlib.sha256(b"source").hexdigest(),
                         "disposition": "context_or_incomplete", "note": "Check context", "target": None}

    def test_preserves_unreviewed(self):
        result = apply([self.row], [self.proposal])[0]
        self.assertFalse(result["training_approved"])
        self.assertEqual(result["review_status"], "unreviewed")
        self.assertIsNone(result["candidate"]["expression"])

    def test_rejects_changed_source(self):
        with self.assertRaises(ValueError):
            apply([{**self.row, "excerpt": "changed"}], [self.proposal])

    def test_rejects_approved_or_unknown(self):
        with self.assertRaises(ValueError):
            apply([{**self.row, "training_approved": True}], [self.proposal])
        with self.assertRaises(ValueError):
            apply([self.row], [{**self.proposal, "id": "b"}])
