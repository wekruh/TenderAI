import unittest
from scripts.stage17_replay import historical, run_case


class Stage17ReplayTests(unittest.TestCase):
    def test_fallback_and_modes(self):
        calls = []
        def answer(q, e, p, mode):
            calls.append(mode)
            return {"mode": mode}
        result = run_case("q", [], {}, {"answer": "old"}, lambda *a: None, answer)
        self.assertEqual(result["stage16"], {"answer": "old"})
        self.assertEqual(calls, ["rules", "semantic", "retry"])

    def test_join_and_no_label_leak(self):
        raw = {"question": "q", "evidence": []}
        prep = {"row": {"question": "q", "procedure": "p", "document": "d", "label": "private"},
                "evidence": [], "hits": [], "names": {}}
        old = {**raw, "stage14": {"answer": "old"}}
        def select(q, e, p):
            self.assertNotIn("label", p["row"])
            return None
        rows = historical({"1": raw}, {"1": prep}, {"1": old}, select,
                          lambda q, e, p, mode: {})
        self.assertEqual(len(rows), 1)
        with self.assertRaises(ValueError):
            historical({"1": raw}, {}, {"1": old}, select, None)
        prep["evidence"] = ["different"]
        with self.assertRaises(ValueError):
            historical({"1": raw}, {"1": prep}, {"1": old}, select, None)


if __name__ == "__main__":
    unittest.main()
