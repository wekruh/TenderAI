import unittest
from scripts.stage19_incremental import incremental


class Incremental19Tests(unittest.TestCase):
    def setUp(self):
        self.scope = dict(document_id="d", procedure_id="p", lot_id=None, version="source")
        self.pages = {1: "main procurement category services"}
        self.candidate = dict(status="answered", guard_reason="scoped_typed_field", answer="Services",
                              sources=[dict(self.scope, page=1, quote="Main procurement category Services")])
        self.abstain = dict(route="cplus", insufficient=True, answer="Insufficient evidence")

    def test_preserve_statusless_answer(self):
        baseline = dict(route="cplus", insufficient=False, answer="Services")
        result = incremental(baseline, self.candidate, self.scope, self.pages)
        self.assertIs(result["output"], baseline)
        self.assertTrue(result["baseline_unverified"])

    def test_recover_only_scoped_typed(self):
        result = incremental(self.abstain, self.candidate, self.scope, self.pages)
        self.assertEqual(result["origin"], "stage19_minilm")
        self.candidate["sources"][0]["procedure_id"] = "other"
        self.assertIs(incremental(self.abstain, self.candidate, self.scope, self.pages)["output"], self.abstain)

    def test_conflicts_and_scope_errors_never_overridden(self):
        for reason in ("conflicting_values", "unknown_scope", "unsupported_qualifier", "invalid_field"):
            baseline = dict(self.abstain, guard_reason=reason)
            self.assertIs(incremental(baseline, self.candidate, self.scope, self.pages)["output"], baseline)

    def test_quote_and_inheritance_rejected(self):
        self.candidate["sources"][0]["quote"] = "invented"
        self.assertIs(incremental(self.abstain, self.candidate, self.scope, self.pages)["output"], self.abstain)
        self.candidate["inherited_unverified"] = True
        self.assertIs(incremental(self.abstain, self.candidate, self.scope, self.pages)["output"], self.abstain)


if __name__ == "__main__":
    unittest.main()
