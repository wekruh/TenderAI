import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts import run_v10_qa_evaluation as runner


class RunnerTests(unittest.TestCase):
    def test_refuses_existing_workspace_and_unmonitored_worker(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                runner.prepare(Path(tmp), Path(tmp), Path(tmp), Path(tmp))
            with patch.dict(os.environ, {}, clear=True), self.assertRaises(ValueError):
                runner.worker(Path(tmp), Path(tmp), Path(tmp))

    def test_worker_routes_one_model_and_three_scoped_sets(self):
        class Search:
            def __init__(self):
                self.calls = []

            def search(self, question, **kwargs):
                self.calls.append((question, kwargs))
                return []

        searches = [Search() for _ in range(3)]
        questions = [{"id": "id", "question": "question", "procedure": "proc"}]
        observed = []
        base_view = SimpleNamespace(model=object())
        tuned_view = object()

        def evaluate(qs, retrieve, base, tuned, base_control, cached_baselines, include_base_direct):
            observed.append((base, tuned, base_control, cached_baselines, include_base_direct))
            self.assertEqual(retrieve(qs[0]), [])
            yield {"id": qs[0]["id"]}

        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp)
            (workspace / "prepared.json").write_text("{}", encoding="utf-8")
            (workspace / "routing.json").write_text(json.dumps({
                "prepared_sha256": runner.file_sha256(workspace / "prepared.json"),
                "routes": {"id": []},
            }), encoding="utf-8")
            adapter = workspace / "adapter"
            adapter.mkdir()
            (adapter / "adapter_model.safetensors").write_bytes(b"test")
            cache = {"id": {}}
            with patch.dict(os.environ, {"TENDERAI_V10_MONITORED": "1"}), \
                 patch.object(runner, "check_prepared", return_value=({"embed": tmp}, questions,
                              questions, questions, cache)), \
                 patch.object(runner, "open_search", return_value=searches) as open_search, \
                 patch("finetune.qa_v10_inference.load_v10", return_value=(base_view, tuned_view)) as load, \
                 patch.object(runner, "iter_evaluation", side_effect=evaluate):
                runner.worker(workspace, workspace, adapter)
            self.assertEqual(load.call_count, 1)
            self.assertEqual(open_search.call_count, 1)
            self.assertEqual([x[-1] for x in observed], [True, False, False])
            self.assertEqual([x[-2] for x in observed], [None, cache, cache])
            self.assertTrue(all(x[0] is base_view.model and x[1] is tuned_view for x in observed))
            for search in searches:
                self.assertEqual(search.calls[0][1]["procedure_ids"], ["proc"])
                self.assertFalse(search.calls[0][1]["rerank"])
            report = json.loads((workspace / "results/run.json").read_text(encoding="utf-8"))
            self.assertEqual(len(report["outputs"]), 3)


if __name__ == "__main__":
    unittest.main()
