import unittest

from scripts.audit_real_split import audit


def sample(ident, procedure, text, status="human_verified"):
    return {"metadata": {"id": ident, "procedure": procedure, "document": "D", "page": 1,
                         "origin": "real_document",
                         "review": {"status": status, "reviewer": "Reviewer", "reviewed_at": "2026-12-13"}},
            "messages": [{"role": "user", "content": text}]}


class SplitAuditTests(unittest.TestCase):
    def test_blocks_same_procedure_even_with_different_text(self):
        result = audit([sample("a", "P", "One two")], [sample("b", "P", "Other text")])
        self.assertIn("procedure_seen_in_development", result["candidates"][0]["reasons"])
        self.assertFalse(result["independent_test_approved"])

    def test_blocks_duplicate_text_across_procedures_and_draft(self):
        result = audit([sample("a", "P", "One two three four five six seven eight")],
                       [sample("b", "Q", "One two three four five six seven eight", "draft")])
        reasons = result["candidates"][0]["reasons"]
        for reason in ("normalized_duplicate", "shared_8word_shingle", "missing_named_human_review"):
            self.assertIn(reason, reasons)

    def test_screening_does_not_approve(self):
        result = audit([sample("a", "P", "One two")], [sample("b", "Q", "Other text")])
        self.assertEqual(result["screened_candidate_count"], 1)
        self.assertFalse(result["independent_test_approved"])
