import unittest
from unittest.mock import patch

from app.stage9_tables import extract_tables, parse_table_page


class TableTests(unittest.TestCase):
    def extract(self, headers, cells):
        records = [{"page": 2, "headers": headers, "cells": cells,
                    "text": "original row", "heading": "Schedule"}]
        with patch("app.stage9_tables._rows", return_value=records):
            return extract_tables("unused.pdf", "doc", "proc", "lot", "v1")

    def test_nullable_price_and_scope(self):
        row = self.extract(["Description", "Quantity", "Frequency", "Price"],
                           ["Mowing", "6", "monthly", None])[0]
        self.assertEqual(row["quantity"], "6")
        self.assertIsNone(row["price"])
        self.assertEqual(row["lot_id"], "lot")
        self.assertEqual(row["page"], 2)
        self.assertEqual(row["text"], "original row")

    def test_duplicate_price_is_ambiguous(self):
        row = self.extract(["Item", "Cost", "Cost"], ["Mowing", "12", "24"])[0]
        self.assertIsNone(row["price"])
        self.assertIn("ambiguous_price", row["uncertainty"])
        self.assertEqual(row["cells"], ["Mowing", "12", "24"])

    def test_wrapped_description(self):
        rows = parse_table_page("Description       Quantity     Frequency     Price\nMowing            7            monthly       £\nof grass                       ", 1)
        self.assertEqual(len(rows), 1)
        self.assertIn("of grass", rows[0]["cells"][0])

    def test_quantity_not_price(self):
        row = self.extract(["Item", "Quantity", "Price (£)"], ["Mowing", "7", None])[0]
        self.assertEqual(row["quantity"], "7")
        self.assertIsNone(row["price"])
