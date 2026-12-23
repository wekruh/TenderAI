import importlib.util
import gzip
import hashlib
import io
import json
import unittest

if not all(importlib.util.find_spec(name) for name in ('requests',)):
    raise unittest.SkipTest('Optional packages are not installed: requests')

from scripts.audit_uk_processes import audit
from scripts.collect_uk_ogl_candidates import REGISTRY
from scripts.collect_uk_structured_queue import partials
from scripts.finalize_uk_review_queue import finalize


class UKReviewTests(unittest.TestCase):
    def test_partial_preserves_evidence_and_rejects_conditionals(self):
        text = "Bidders must demonstrate a Current Ratio of no less than 0.9."
        suggestions = partials(text)
        self.assertEqual(suggestions[0]["proposal"]["expression"]["value"], 0.9)
        self.assertIn(suggestions[0]["excerpt"], text)
        self.assertFalse(partials("If required, bidders must demonstrate a Current Ratio of no less than 0.9."))

    def test_finalize_excludes_duplicates_and_reserves_by_procedure(self):
        rows = [dict(text=text, source=dict(ocid=ocid), status="unreviewed", training_approved=False)
                for text, ocid in (("A", "1"), ("B", "2"), ("B", "3"), ("C", "4"))]
        audit_result = dict(rows=4, errors=[], possible_reserved_alias_ids=[],
                            same_buyer_title_groups=[])
        result = finalize(rows, audit_result, [rows[0]])
        self.assertEqual([r["partition"] for r in result], ["diagnostic_reserved", "candidate_unassigned"])
        with self.assertRaises(ValueError):
            finalize(rows, {**audit_result, "errors": ["bad"]}, [])

    def test_archive_pointer_and_hash_are_checked(self):
        url = REGISTRY + "/download?name=2024.jsonl.gz"
        record = dict(ocid="test", id="release", date="date", buyer=dict(id="buyer"),
                      tender=dict(title="Example", description="Source text"))
        line = (json.dumps(record) + "\n").encode()
        row = dict(id="candidate", text="Source text", status="unreviewed",
                   training_approved=False, partial_suggestions=[],
                   source=dict(archive_url=url, archive_line=1, ocid="test", release_id="release",
                               release_date="date", compiled_record_sha256=hashlib.sha256(line).hexdigest(),
                               json_pointer="/tender/description"))
        result = audit([row], set(), fetch=lambda _: io.BytesIO(gzip.compress(line)))
        self.assertEqual(result["errors"], [])
        row["text"] = "Changed"
        self.assertTrue(audit([row], set(), fetch=lambda _: io.BytesIO(gzip.compress(line)))["errors"])


if __name__ == "__main__":
    unittest.main()
