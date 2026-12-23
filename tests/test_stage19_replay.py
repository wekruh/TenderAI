import tempfile
import unittest
from pathlib import Path
from scripts.stage19_replay import compare, private_path


class Replay19Tests(unittest.TestCase):
    def test_model_disabled_never_routes(self):
        calls = []
        def answer(q, index, scope, **kwargs):
            calls.append(kwargs)
            return {"status": "answered"}
        result = compare("q", "index", {}, {"answer": "old"}, None, answer, False)
        self.assertEqual(result["minilm"]["guard_reason"], "model_unavailable")
        self.assertEqual(len(calls), 2)

    def test_null_intent_abstains(self):
        calls = []
        def answer(*args, **kwargs):
            calls.append(kwargs)
            return {}
        result = compare("q", "index", {}, None, None, answer, True)
        self.assertEqual(result["minilm"]["guard_reason"], "unknown_intent")
        self.assertEqual(len(calls), 2)

    def test_fallback_scope_forwarded(self):
        calls = []
        def answer(q, index, scope, **kwargs):
            calls.append((scope, kwargs))
            return {}
        scope = {"document_id": "d"}
        compare("q", "index", scope, {"answer": "old"}, {"intent": "category"}, answer, True)
        self.assertEqual(len(calls), 4)
        self.assertTrue(all(s == scope for s, _ in calls))

    def test_private_path_rejects_workspace(self):
        with self.assertRaises(ValueError):
            private_path(Path(__file__))


if __name__ == "__main__":
    unittest.main()
