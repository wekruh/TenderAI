import unittest
from scripts.refine_v6_drafts import amount, propose, check_source_support
from scripts.collect_uk_selection_criteria import extract, OGL


class RefinedDraftTests(unittest.TestCase):
    def test_amount_formats(self):
        self.assertEqual(amount("250 000"), 250000)
        self.assertEqual(amount("50,000.00"), 50000)
        self.assertEqual(amount("140.000,50"), 140000.5)

    def test_explicit_window(self):
        text = "The average annual turnover for the last three financial years must be at least EUR 250 000."
        target = propose(text)
        self.assertEqual(target["expression"]["window_years"], 3)
        self.assertTrue(check_source_support(text, target))

    def test_ambiguous_abstains(self):
        self.assertIsNone(propose("The minimum average annual turnover of the tenderer shall be of 50,000.00 EUR or less."))

    def test_publisher_criteria_unreviewed(self):
        package = {"license": OGL, "releases": [{"ocid": "a", "id": "b",
            "tender": {"selectionCriteria": {"criteria": [{"description": "Provide evidence", "type": "technical"}]}}}]}
        rows = extract(package)
        self.assertEqual(len(rows), 1)
        self.assertFalse(rows[0]["training_approved"])
        with self.assertRaises(ValueError):
            extract({**package, "license": "unknown"})
