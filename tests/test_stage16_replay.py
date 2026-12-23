import tempfile
import unittest
from pathlib import Path

from scripts.stage16_replay import read_rows, read_prepared, replay


class ReplayTests(unittest.TestCase):
    def fixture(self):
        evidence = [{"text": "source"}]
        raw = {"question": "question", "evidence": evidence}
        prep = {"row": {"question": "question", "procedure": "p", "document": "d"},
                "evidence": evidence, "hits": [], "names": {}, "reference": "secret"}
        old = {**raw, "stage14": {"answer": "old"}}
        return {"a": raw}, {"a": prep}, {"a": old}

    def test_arms_and_no_reference_leak(self):
        raw, prep, old = self.fixture()
        def select(q, evidence, safe):
            self.assertNotIn("reference", safe)
            self.assertEqual(set(safe["row"]), {"question", "procedure", "document"})
            return {"answer": "new"}
        def verify(q, answer, evidence, safe):
            return {"checked": answer["answer"]}
        row = replay(raw, prep, old, select, verify)[0]
        self.assertEqual(row["verification"]["checked"], "old")
        self.assertEqual(row["combined"]["checked"], "new")

    def test_fallback(self):
        raw, prep, old = self.fixture()
        row = replay(raw, prep, old, lambda *a: None, lambda q, a, *b: a)[0]
        self.assertEqual(row["selection"], row["stage14"])

    def test_mismatch_rejected(self):
        raw, prep, old = self.fixture()
        prep["a"]["row"]["question"] = "other"
        with self.assertRaises(ValueError):
            replay(raw, prep, old, None, None)
        with self.assertRaises(ValueError):
            replay(raw, {}, old, None, None)

    def test_duplicate_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "rows.jsonl"
            p.write_text('{"id":"a"}\n', encoding="utf8")
            self.assertEqual(len(read_rows(p)), 1)
            with self.assertRaises(ValueError):
                read_prepared([p, p])
            p.write_text('{"id":"a"}\n{"id":"a"}\n', encoding="utf8")
            with self.assertRaises(ValueError):
                read_rows(p)


if __name__ == "__main__":
    unittest.main()
