import unittest
from scripts.stage17_incremental import incremental


class IncrementalTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.candidate = {"status": "answered", "guard_reason": "typed_field",
                          "sources": [{"quote": "field"}], "answer": "field"}

    def retry(self, *args, **kwargs):
        self.calls.append(kwargs)
        return self.candidate

    def test_preserve_answer_without_status(self):
        baseline = {"route": "cplus", "insufficient": False, "answer": "value"}
        result = incremental("q", [], {}, baseline, self.retry)
        self.assertIs(result["output"], baseline)
        self.assertTrue(result["baseline_unverified"])
        self.assertFalse(self.calls)

    def test_retry_only_actual_abstention(self):
        baseline = {"route": "cplus", "insufficient": True, "answer": "Insufficient evidence"}
        result = incremental("q", [], {}, baseline, self.retry)
        self.assertEqual(result["origin"], "stage17_retry")
        self.assertEqual(self.calls, [{"mode": "retry"}])

    def test_conflict_never_overridden(self):
        baseline = {"route": "cplus", "insufficient": True, "guard_reason": "conflict"}
        self.assertIs(incremental("q", [], {}, baseline, self.retry)["output"], baseline)
        self.assertFalse(self.calls)
        baseline.pop("guard_reason")
        self.candidate = {"status": "abstain", "guard_reason": "conflicting_values"}
        self.assertIs(incremental("q", [], {}, baseline, self.retry)["output"], baseline)

    def test_missing_evidence_not_accepted(self):
        baseline = {"route": "cplus", "insufficient": True}
        self.candidate["sources"] = []
        self.assertIs(incremental("q", [], {}, baseline, self.retry)["output"], baseline)


if __name__ == "__main__":
    unittest.main()
