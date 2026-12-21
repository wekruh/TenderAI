import json
from pathlib import Path
import tempfile
import unittest

from scripts.stage22_replay import replay, run_case


class FakeIndex:
    def __init__(self):
        self.calls = []

    def query(self, question, scope, *, cross_page=True):
        self.calls.append((question, dict(scope), cross_page))
        return {"candidates": [{"value": "x"}] * (2 if cross_page else 1),
                "reason": "test"}


class ReplayTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"document_id": "a" * 64, "procedure_id": "proc",
                      "lot_id": None, "version": "source"}
        self.baseline = {"answer": "original", "status": "answered"}

    def test_modes_share_baseline_and_query_settings(self):
        index = FakeIndex()
        calls = []

        def verify(question, baseline, candidates, scope, index, *, mode):
            calls.append((mode, baseline, len(candidates)))
            return {"answer": mode}

        result = run_case("question", self.baseline, self.scope, index, verify)
        self.assertIs(result["stage19"], self.baseline)
        self.assertEqual([x[2] for x in index.calls], [False, True])
        self.assertEqual([(x[0], x[2]) for x in calls],
                         [("scope", 1), ("cross", 2), ("verify", 2)])
        self.assertTrue(all(x[1] is self.baseline for x in calls))
        self.assertEqual(result["diagnostics"]["cross_page_candidates"], 2)
        self.assertEqual(self.baseline["answer"], "original")

    def test_reject_incomplete_scope_and_invalid_candidates(self):
        with self.assertRaises(ValueError):
            run_case("q", self.baseline, {"document_id": "doc"}, FakeIndex(), None)
        index = FakeIndex()
        index.query = lambda *a, **kw: {"candidates": None}
        with self.assertRaises(ValueError):
            run_case("q", self.baseline, self.scope, index, lambda *a, **kw: {})

    def test_targeted_is_separate_opt_in(self):
        index = FakeIndex()
        def verify(question, baseline, candidates, scope, index, *, mode):
            return {"answer": mode}
        original = run_case("q", self.baseline, self.scope, index, verify)
        expanded = run_case("q", self.baseline, self.scope, index, verify, targeted=True)
        self.assertNotIn("targeted", original)
        self.assertEqual(expanded.pop("targeted")["answer"], "targeted")
        self.assertEqual(original, expanded)

    def test_replay_projects_inputs_and_checks_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / ("a" * 64 + ".jsonl")
            path.write_text("{}\n", encoding="utf8")
            manifest = {"doc.pdf": {"path": str(path), "scope": self.scope}}
            questions = [{"id": "q1", "question": "question", "document": "doc.pdf",
                          "procedure": "proc", "answer": "secret"}]
            baselines = {"q1": {"question": "question", "stage19": self.baseline}}
            seen = []

            def factory(p):
                self.assertEqual(p, path.resolve())
                index = FakeIndex()
                seen.append(index)
                return index

            def verify(question, baseline, candidates, scope, index, *, mode):
                self.assertEqual(question, "question")
                self.assertNotIn("answer", scope)
                return {"answer": mode}

            rows = replay(questions, baselines, manifest, root, factory, verify, "stage19")
            self.assertEqual(len(rows), 1)
            self.assertEqual(len(seen), 1)
            self.assertNotIn("secret", json.dumps(rows))
            with self.assertRaises(ValueError):
                replay(questions * 2, baselines, manifest, root, factory, verify, "stage19")
            with self.assertRaises(ValueError):
                replay(questions, {}, manifest, root, factory, verify, "stage19")
            baselines["q1"]["question"] = "different"
            with self.assertRaises(ValueError):
                replay(questions, baselines, manifest, root, factory, verify, "stage19")

    def test_reject_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "index"
            root.mkdir()
            questions = [{"id": "q", "question": "q", "document": "d", "procedure": "proc"}]
            manifest = {"d": {"path": str(root.parent / "outside.jsonl"), "scope": self.scope}}
            with self.assertRaises(ValueError):
                replay(questions, {"q": {"question": "q", "stage19": self.baseline}},
                       manifest, root, FakeIndex, None, "stage19")


if __name__ == "__main__":
    unittest.main()
