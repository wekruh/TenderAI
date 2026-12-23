import unittest

from app.stage9_solver import solve, requested_fields


class SolverTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(description="Grass cutting Civic Centre", quantity="7",
                        frequency="Monthly", price=None, document_id="doc",
                        procedure_id="proc", page=3, text="Grass cutting 7 Monthly",
                        uncertainty=["approximate_column_alignment"])

    def test_multifield(self):
        result = solve("What quantity and frequency for grass cutting?", [self.row])
        self.assertEqual(result["values"], {"quantity": "7", "frequency": "Monthly"})
        self.assertEqual(result["source"]["page"], 3)

    def test_missing_price_is_not_zero(self):
        result = solve("What is the cost for grass cutting?", [self.row])
        self.assertEqual(result["reason"], "missing_field")

    def test_tied_rows_abstain(self):
        result = solve("What quantity for grass cutting?", [self.row, dict(self.row)])
        self.assertEqual(result["reason"], "ambiguous_row")

    def test_scope(self):
        result = solve("What quantity for grass cutting?", [self.row], document_id="other")
        self.assertEqual(result["reason"], "no_matching_row")

    def test_non_table_question(self):
        self.assertEqual(requested_fields("When does the contract commence?"), [])

    def test_uncertain(self):
        self.row["uncertainty"] = ["ambiguous_quantity"]
        self.assertEqual(solve("What quantity for grass cutting?", [self.row])["reason"],
                         "uncertain_extraction")
