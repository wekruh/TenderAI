import unittest

from scripts.draft_v6_candidates import group_similar_drafts, suggest, suggest_for_review


class DraftTests(unittest.TestCase):
    def test_turnover_and_window(self):
        target = suggest(
            "The minimum average annual turnover of the tenderer shall be "
            "of 50,000.00 EUR during the last two years."
        )
        self.assertEqual(target["expression"]["value"], 50000)
        self.assertEqual(target["expression"]["window_years"], 2)

    def test_unresolved_is_explicit(self):
        target, note = suggest_for_review(
            "The tenderer must have annual turnover of 100 EUR in each year."
        )
        self.assertIsNone(target["expression"])
        self.assertIn("unresolved", note)

    def test_similar_groups_stay_together(self):
        rows = [
            dict(group="a", tentative_partition="train", excerpt="Minimum annual turnover 500 EUR"),
            dict(group="b", tentative_partition="test", excerpt="Minimum annual turnover 600 EUR"),
        ]
        group_similar_drafts(rows)
        self.assertEqual(rows[0]["group"], rows[1]["group"])
        self.assertEqual(rows[0]["tentative_partition"], "test")
        self.assertEqual(rows[0]["source_group"], "a")

    def test_negation_rejected(self):
        self.assertIsNone(suggest(
            "The minimum average annual turnover of the tenderer shall not be "
            "of 50,000.00 EUR."
        ))


if __name__ == "__main__":
    unittest.main()
