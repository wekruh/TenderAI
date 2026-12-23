import unittest

from app.stage22_verify import verify
from app.stage22_scope import ScopeIndex


SCOPE = {"document_id": "doc", "procedure_id": "proc", "lot_id": None,
         "version": "v1", "sha256": "digest"}


def candidate(field, value, quote, role="procurement"):
    source = dict(SCOPE, page=1, quote=quote, start=0, end=len(quote))
    return {"field": field, "role": role, "value": value,
            "scope": SCOPE.copy(), "sources": [source]}


class Index:
    def query(self, question, scope, *, cross_page):
        return {"reason": "no_scoped_field"}

    def accept(self, c, q, scope, *, cross_page):
        return c.get("scope") == scope


class VerificationTests(unittest.TestCase):
    def run_verify(self, q, cs, mode="verify"):
        return verify(q, {"answer": "unverified", "status": "answered"},
                      cs, SCOPE, Index(), mode=mode)

    def test_scoped_modes_preserve_inheritance(self):
        for mode in ("scope", "cross"):
            result = self.run_verify("What is the value?", [], mode)
            self.assertTrue(result["inherited_unverified"])
            self.assertEqual(result["answer"], "unverified")
        self.assertEqual(self.run_verify("What is the value?", [])["status"], "abstain")

    def test_actual_award_requires_award_evidence(self):
        c = candidate("contract_value", "£100", "Estimated value £100")
        self.assertEqual(self.run_verify("What was actually paid?", [c])["status"], "abstain")
        self.assertEqual(self.run_verify("Who ultimately won?", [c])["status"], "abstain")

    def test_example_is_not_a_cap(self):
        c = candidate("contract_value", "£53", "For example, the bid is £53")
        self.assertEqual(self.run_verify("What is the maximum price?", [c])["status"], "abstain")
        c = candidate("contract_value", "£53", "The maximum price is £53")
        self.assertEqual(self.run_verify("What is the maximum price?", [c])["answer"], "£53")

    def test_vat_and_dates_need_both_parts(self):
        c = candidate("contract_value", "£100 excluding VAT", "£100 excluding VAT")
        self.assertEqual(self.run_verify("What are values excluding and including VAT?", [c])["status"], "abstain")
        c = candidate("contract_dates", "1 May 2025", "1 May 2025")
        self.assertEqual(self.run_verify("What are the start and end dates?", [c])["status"], "abstain")

    def test_conditions_and_conflicts(self):
        c = candidate("eligibility", "50%", "Allocation is 50%")
        self.assertEqual(self.run_verify("Under what conditions is 50% permitted?", [c])["status"], "abstain")
        a = candidate("contract_value", "£100", "Estimated value £100")
        b = candidate("contract_value", "£200", "Estimated value £200")
        self.assertEqual(self.run_verify("What is the estimated value?", [a, b])["guard_reason"], "conflicting_candidates")

    def test_scope_and_source_integrity(self):
        c = candidate("contract_value", "£100", "Estimated value £100")
        c["scope"] = dict(SCOPE, version="v2")
        self.assertEqual(self.run_verify("What is the value?", [c])["status"], "abstain")
        c["scope"] = SCOPE.copy()
        c["sources"][0]["quote"] = "Estimated value £200"
        self.assertEqual(self.run_verify("What is the value?", [c])["status"], "abstain")

    def test_bad_mode(self):
        with self.assertRaises(ValueError):
            self.run_verify("What is the value?", [], "other")

    def test_outside_domain_retains_only_unverified_provenance(self):
        baseline = {"answer": "The service runs weekly.", "status": "answered",
                    "sources": [dict(SCOPE, page=1, quote="The service runs weekly.")]}
        r = verify("How often does the service run?", baseline, [], SCOPE, Index(), mode="targeted")
        self.assertTrue(r["inherited_unverified"])
        self.assertEqual(r["sources"], baseline["sources"])
        self.assertEqual(verify("How often does the service run?", baseline, [], SCOPE, Index())["status"], "abstain")
        baseline["sources"][0]["version"] = "other"
        self.assertEqual(verify("How often does the service run?", baseline, [], SCOPE, Index())["status"], "abstain")
        self.assertEqual(verify("What is the contract value?", baseline, [], SCOPE, Index(),
                                mode="targeted")["status"], "abstain")

    def test_targeted_positive_conflict_and_partial_claims(self):
        baseline = {"answer": "£53", "sources": [dict(SCOPE, quote="For example, £53")]}
        self.assertEqual(verify("What is the maximum rate?", baseline, [], SCOPE, Index(),
                                mode="targeted")["status"], "abstain")
        c = candidate("enterprise_suitability", "SME", "Particular suitability SME")
        self.assertEqual(self.run_verify("Which two enterprise categories are suitable?", [c])["status"], "abstain")
        c = candidate("contract_value", "£100", "Estimated value £100")
        self.assertEqual(self.run_verify("What is the value and when does it start?", [c])["status"], "abstain")

    def test_required_examples_and_unrelated_eligibility(self):
        c = candidate("eligibility", "Suppliers must provide insurance.",
                      "Suppliers must provide insurance.", "supplier")
        self.assertEqual(self.run_verify("What examples must suppliers provide?", [c])["status"], "abstain")
        b = {"answer": "Two examples are required.", "sources": []}
        r = verify("What examples must suppliers provide?", b, [c], SCOPE, Index(), mode="targeted")
        self.assertEqual(r["answer"], b["answer"])
        self.assertTrue(r["inherited_unverified"])

    def test_named_lot_failure_never_inherits(self):
        class MissingLot(Index):
            def query(self, question, scope, *, cross_page):
                return {"reason": "unresolved_named_lot"}
        r = verify("What is the value for the named lot?", {"answer": "£100"}, [],
                   SCOPE, MissingLot(), mode="targeted")
        self.assertEqual(r["status"], "abstain")

    def test_strict_inheritance_requires_bound_nonempty_spans(self):
        text = "The service runs weekly."
        index = ScopeIndex.from_records([dict(SCOPE, kind="page", page=1, text=text)])
        source = dict(SCOPE, page=1, start=0, end=len(text), quote=text)
        baseline = {"answer": text, "status": "answered", "sources": [source]}
        self.assertTrue(verify("How often does the service run?", baseline, [], SCOPE, index)
                        ["inherited_unverified"])
        for sources in ([], [{}], [dict(source, version="v2")], [dict(source, quote="wrong")]):
            baseline["sources"] = sources
            self.assertEqual(verify("How often does the service run?", baseline, [], SCOPE, index)
                             ["status"], "abstain")

    def test_real_index_roles_lots_and_cross_page(self):
        def page(n, text):
            return dict(SCOPE, kind="page", page=n, text=text)
        index = ScopeIndex.from_records([
            page(1, "Total value (estimated)\n£100 excluding VAT"),
            page(2, "£120 including VAT\nMain procurement category\nServices\n"
                    "Particular suitability\nSmall and medium-sized enterprises (SME)"),
        ])
        q = "What is the estimated value excluding and including VAT?"
        single = index.query(q, SCOPE, cross_page=False)["candidates"]
        cross = index.query(q, SCOPE, cross_page=True)["candidates"]
        self.assertFalse(single)
        self.assertTrue(cross)
        self.assertEqual(verify(q, {}, cross, SCOPE, index)["status"], "answered")
        q = "What SME suitability is stated?"
        cs = index.query(q, SCOPE)["candidates"]
        self.assertEqual(verify(q, {}, cs, SCOPE, index)["status"], "answered")
        q = "What main procurement category is specified?"
        cs = index.query(q, SCOPE)["candidates"]
        self.assertEqual(verify(q, {}, cs, SCOPE, index)["answer"], "Services")

    def test_real_index_rejects_wrong_lot_and_buyer_reference(self):
        index = ScopeIndex.from_records([dict(
            SCOPE, kind="page", page=1, text="Lot 1\nEstimated value\n£100 including VAT\n"
            "Lot 2\nEstimated value\n£200 including VAT\nBuyer reference\nB123")])
        q = "What is the estimated value for lot 1?"
        cs = index.query(q, SCOPE)["candidates"]
        self.assertEqual(verify(q, {}, cs, SCOPE, index)["answer"], "£100 including VAT")
        self.assertFalse(index.query("What is the supplier reference for lot 2?", SCOPE)["candidates"])
