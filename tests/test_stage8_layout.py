import unittest
from app.stage8_layout import parse_layout, check_price_support


class LayoutTests(unittest.TestCase):
    def test_blank_price_not_zero(self):
        text = "SCHEDULE OF WORKS\nDescription           Quantity     Frequency    Price\nGrass cutting         7            monthly"
        records = parse_layout(text, 4)
        row = next(r for r in records if r["kind"] == "table_row")
        self.assertEqual(row["page"], 4)
        self.assertEqual(row["columns"], ["Description", "Quantity", "Frequency", "Price"])
        self.assertEqual(row["cells"], ["Grass cutting", "7", "monthly", None])
        self.assertEqual(row["heading"], "SCHEDULE OF WORKS")

    def test_unrecognized_alignment_kept(self):
        records = parse_layout("Some words    more words", 1)
        self.assertEqual(records[0]["kind"], "aligned_text")

    def test_no_header_no_invented_columns(self):
        records = parse_layout("Item A     7", 1)
        self.assertEqual(records[0]["columns"], [])

    def test_page_local_headers(self):
        self.assertEqual(parse_layout("Some text", 2)[0]["heading"], "")

    def test_count_is_not_price(self):
        evidence = [{"text": "Grass cutting 7 times", "layout_context": [
            {"columns": ["Work", "Frequency", "Cost"], "cells": ["Grass cutting", "7", None]}]}]
        self.assertFalse(check_price_support("The cost is £7.", evidence)[0])
        self.assertFalse(check_price_support("The cost is 7.", evidence)[0])

    def test_explicit_price_cell(self):
        evidence = [{"text": "", "layout_context": [
            {"columns": ["Work", "Frequency", "Cost (£)"], "cells": ["Grass cutting", "7", "14"]}]}]
        self.assertTrue(check_price_support("The cost is £14.", evidence)[0])
        self.assertFalse(check_price_support("The cost is £7.", evidence)[0])

    def test_explicit_prose_price(self):
        evidence = [{"text": "The fee is £25 per visit. There are 7 visits."}]
        self.assertTrue(check_price_support("The fee is £25.", evidence)[0])
        self.assertFalse(check_price_support("The fee is £7.", evidence)[0])

    def test_dates_and_durations_are_not_prices(self):
        for answer in ("The contract starts in 2027 and the cost is reviewed annually.",
                       "The fee review date is 1 April 2027.",
                       "The contract period is 14 days.",
                       "The rate is 2025."):
            self.assertTrue(check_price_support(answer, [])[0], answer)


if __name__ == "__main__":
    unittest.main()
