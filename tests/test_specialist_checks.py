import unittest
from core.extraction.specialist_checks import check_specialists


def target(expr):
    return {'type': 'financial_turnover', 'scope': 'company',
            'mandatory': 'mandatory', 'expression': expr}


class SpecialistTests(unittest.TestCase):
    def test_currency_conflict_keeps_original_tree(self):
        expr = {'op': 'ge', 'field': 'turnover_average', 'value': 500, 'currency': 'EUR'}
        original = target(expr)
        guarded, info = check_specialists(original, 'At least GBP 500 turnover.')
        self.assertTrue(info['unresolved'])
        self.assertIsNone(guarded['expression'])
        self.assertEqual(original['expression'], expr)

    def test_no_implicit_currency(self):
        expr = {'op': 'ge', 'field': 'turnover_average', 'value': 500, 'currency': 'EUR'}
        guarded, info = check_specialists(target(expr), 'Turnover of 500.')
        self.assertFalse(info['unresolved'])
        self.assertEqual(guarded['expression'], expr)

    def test_certification_and_count_review(self):
        expr = {'op': 'and', 'args': [
            {'op': 'contains', 'field': 'certifications', 'value': 'ISO 27001'},
            {'op': 'ge', 'field': 'experience_years', 'value': 5}]}
        guarded, info = check_specialists(target(expr), 'ISO 9001 and 5 projects')
        self.assertFalse(info['unresolved'])
        self.assertEqual(len(info['findings']), 2)
        self.assertEqual(guarded['expression'], expr)
