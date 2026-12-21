import unittest

from app.stage16_evidence import scoped_evidence, select


def record(text, page=1, **kw):
    return dict(document_id="doc", procedure_id="proc", lot_id=None,
                version="v1", page=page, text=text) | kw


class EvidenceSelectorTests(unittest.TestCase):
    def test_actual_value_cannot_use_estimated_field(self):
        a = record("Total value (estimated)\n£120")
        self.assertIsNone(select("What is the actual estimated contract value?", [a], {}))

    def test_complete_values_and_quote(self):
        text = ("Total value (estimated)\n£120 excluding VAT\n£144 including VAT\n"
                "Above the relevant threshold\nContract dates (estimated)\n1 July 2027 to 30 June 2030")
        result = select("What estimated contract values are given including and excluding VAT?",
                        [record(text)], {})
        self.assertEqual(result["answer"], "£120 excluding VAT £144 including VAT")
        self.assertIn(result["sources"][0]["quote"], text)

    def test_dates_and_single_endpoint(self):
        text = "Contract dates (estimated)\n1 July 2027 to 30 June 2030\nPossible extension to 2032"
        self.assertEqual(select("What are the estimated contract dates?", [record(text)], {})["answer"],
                         "1 July 2027 to 30 June 2030")
        result = select("What is the estimated contract end date?", [record(text)], {})
        self.assertEqual(result["answer"], "30 June 2030")
        self.assertIn(result["sources"][0]["quote"], text)

    def test_conflicting_values_and_scopes_abstain(self):
        a = record("Procedure type\nOpen procedure")
        b = record("Procedure type\nRestricted procedure", page=2)
        self.assertIsNone(select("What procedure type is specified?", [a, b], {}))
        b["lot_id"] = "lot2"
        self.assertEqual(scoped_evidence("", [a, b], {}), [])
        self.assertIsNone(select("What procedure type is specified?", [a, b], {}))

    def test_secondary_retrieval_cannot_cross_scope(self):
        a = record("Main procurement category\nServices")
        b = record("Main procurement category\nWorks", document_id="other")
        result = select("What main procurement category is specified?", [a], {"hits": [b]})
        self.assertEqual(result["answer"], "Services")
        self.assertEqual(result["sources"][0]["document_id"], "doc")

    def test_secondary_context_can_supply_field(self):
        a = record("Unrelated paragraph")
        b = record("Unrelated paragraph", context="Tender submission deadline\n2 May 2028")
        result = select("What is the tender submission deadline?", [a], {"hits": [b]})
        self.assertEqual(result["answer"], "2 May 2028")

    def test_distinct_deadlines_and_missing_value(self):
        a = record("Enquiry deadline\n2 May 2028\nTender submission deadline\n4 May 2028")
        self.assertEqual(select("What is the enquiry deadline?", [a], {})["answer"], "2 May 2028")
        self.assertIsNone(select("What is the tender submission deadline?", [record("Enquiry deadline\n2 May 2028")], {}))

    def test_missing_vat_and_unrelated_question(self):
        a = record("Total value (estimated)\n£120 excluding VAT")
        self.assertIsNone(select("What estimated contract values including and excluding VAT?", [a], {}))
        self.assertIsNone(select("What bank account number should be used?", [a], {}))

    def test_ambiguous_pages_abstain(self):
        a = record("Award criteria\nQuality")
        b = record("Award criteria\nQuality", page=2)
        self.assertIsNone(select("On which page are the award criteria?", [a, b], {}))

    def test_following_fields_do_not_spill(self):
        text = ("Languages that may be used for submission\nWelsh\nEnglish\n"
                "Award decision date (estimated)\n12 May 2030")
        result = select("Which languages may bidders use for their submission?", [record(text)], {})
        self.assertEqual(result["answer"], "Welsh English")
        self.assertIn(result["sources"][0]["quote"], text)
        text = ("Procedure type\nCompetitive flexible procedure\n"
                "Competitive flexible procedure description\nFurther detail")
        self.assertEqual(select("What procedure type is used?", [record(text)], {})["answer"],
                         "Competitive flexible procedure")
        text = ("Contract dates (estimated)\n1 May 2030 to 30 April 2035\n"
                "5 years, 10 days\nContract period")
        self.assertEqual(select("What are the estimated contract dates?", [record(text)], {})["answer"],
                         "1 May 2030 to 30 April 2035")

    def test_supplier_heading_does_not_join_language(self):
        text = ("Languages that may be used for submission\nEnglish\n"
                "Suppliers to be invited to tender\n3 to 10 suppliers")
        self.assertEqual(select("Which language may bidders use for their submission?",
                                [record(text)], {})["answer"], "English")


if __name__ == "__main__":
    unittest.main()
