import unittest
from unittest.mock import patch

from app.stage17_answer import answer, hybrid


def record(text, page=1, **overrides):
    return dict(document_id="d", procedure_id="p", lot_id=None, version="v",
                page=page, text=text, **overrides)


class Stage17AnswerTests(unittest.TestCase):
    def test_inherited_out_of_domain_requires_scoped_quote(self):
        item = record("The school seeks a managed catering service.")
        source = {k: item[k] for k in ("document_id", "procedure_id", "lot_id", "version", "page")}
        source["quote"] = item["text"]
        baseline = dict(answer=item["text"], sources=[source], status="answered")
        result = hybrid("What service does the school seek?", [item], {}, baseline)
        self.assertTrue(result["inherited_unverified"])
        self.assertEqual(result["answer"], baseline["answer"])
        source["document_id"] = "other"
        self.assertEqual(hybrid("What service does the school seek?", [item], {}, baseline)["status"], "abstain")

    def test_typed_rejections_cannot_inherit(self):
        item = record("Total value (estimated)\n£100 excluding VAT")
        source = {k: item[k] for k in ("document_id", "procedure_id", "lot_id", "version", "page")}
        source["quote"] = item["text"]
        baseline = dict(answer="£100 excluding VAT", sources=[source], status="answered")
        q = "What estimated contract values are given including and excluding VAT?"
        self.assertEqual(hybrid(q, [item], {}, baseline, "rules")["status"], "abstain")
        self.assertEqual(hybrid("What bank account should be used?", [item], {}, baseline)["status"], "abstain")

    def test_unrelated_bank_account_never_uses_organisation_identifier(self):
        item = record("Public Procurement Organisation Number\nPBCG-9824-CBNP")
        q = "What bank account number should the supplier use?"
        for mode in ("rules", "semantic", "retry"):
            self.assertEqual(answer(q, [item], {"hits": [item]}, mode)["status"], "abstain")

    @patch("app.stage17_answer.rule_route")
    def test_money_qualifiers_and_conflict(self, router):
        router.return_value = {"intent": "value", "label": r"Total value \(estimated\)"}
        q = "What estimated contract values are given including and excluding VAT?"
        item = record("Total value (estimated)\n£100 excluding VAT\n£120 including VAT")
        self.assertEqual(answer(q, [item], {}, "rules")["answer"],
                         "£100 excluding VAT £120 including VAT")
        bad = record("Total value (estimated)\n£200 excluding VAT\n£240 including VAT", 2)
        self.assertEqual(answer(q, [item, bad], {}, "rules")["guard_reason"], "conflicting_values")
        partial = record("Total value (estimated)\n£100 excluding VAT")
        self.assertEqual(answer(q, [partial], {}, "rules")["status"], "abstain")

    @patch("app.stage17_answer.rule_route")
    def test_electronic_polarity(self, router):
        router.return_value = {"intent": "electronic_submission",
                               "label": "Tenders may be submitted electronically"}
        item = record("Tenders may be submitted electronically\nNo")
        self.assertEqual(answer("Are electronic tenders permitted?", [item], {}, "rules")["answer"],
                         "No, electronic tenders are not permitted.")
        self.assertEqual(answer("Are electronic tenders not permitted?", [item], {}, "rules")["status"],
                         "abstain")

    @patch("app.stage17_answer.rule_route")
    def test_distinct_deadline_labels(self, router):
        router.return_value = {"intent": "submission_deadline", "label": "Tender submission deadline"}
        item = record("Deadline for requests to participate\n4 January 2027")
        self.assertEqual(answer("When must tenders be submitted?", [item], {}, "rules")["status"], "abstain")
        item = record("Tender submission deadline\n12 February 2027, 12:00pm")
        self.assertEqual(answer("When must tenders be submitted?", [item], {}, "rules")["answer"],
                         "12 February 2027, 12:00pm")

    @patch("app.stage17_answer.route")
    def test_retry_only_same_scope(self, router):
        router.return_value = {"intent": "award_decision", "label": r"Award decision date \(estimated\)"}
        kb = [record("Unrelated field")]
        hit = record("Award decision date (estimated)\n24 February 2027")
        q = "When is the award decision expected?"
        self.assertEqual(answer(q, kb, {"hits": [hit]}, "semantic")["status"], "abstain")
        self.assertEqual(answer(q, kb, {"hits": [hit]}, "retry")["answer"], "24 February 2027")
        hit["document_id"] = "other"
        self.assertEqual(answer(q, kb, {"hits": [hit]}, "retry")["status"], "abstain")

    @patch("app.stage17_answer.rule_route")
    def test_date_range_requires_both_dates(self, router):
        router.return_value = {"intent": "contract_dates", "label": r"Contract dates \(estimated\)"}
        item = record("Contract dates (estimated)\n1 July 2027 to 30 June 2030\nPossible extension")
        self.assertEqual(answer("What are the estimated contract dates?", [item], {}, "rules")["answer"],
                         "1 July 2027 to 30 June 2030")
        item["text"] = "Contract dates (estimated)\n1 July 2027"
        self.assertEqual(answer("What are the estimated contract dates?", [item], {}, "rules")["status"],
                         "abstain")


if __name__ == "__main__":
    unittest.main()
