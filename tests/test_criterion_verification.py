import unittest

from core.extraction.criterion_verification import leaves, verify_proposal


def target(expression):
    return dict(type='past_projects', scope='company', mandatory='mandatory', expression=expression)


def project(value, op='ge'):
    return dict(op=op, field='similar_projects', value=value)


class CriterionVerificationTests(unittest.TestCase):
    def test_preserves_logic_and_paths(self):
        expr = {'op': 'or', 'args': [project(2), {'op': 'not', 'arg': project(3)}]}
        self.assertEqual([p for p, _ in leaves(expr)], [(0,), (1, 'not')])
        checked, info = verify_proposal(target(expr), 'At least two or three projects.')
        self.assertEqual(checked['expression'], expr)
        self.assertTrue(info['requires_human_review'])

    def test_missing_branch_resolves_whole_expression_to_unknown(self):
        expr = {'op': 'and', 'args': [project(2), project(8)]}
        checked, info = verify_proposal(target(expr), 'At least two projects.')
        self.assertIsNone(checked['expression'])
        self.assertTrue(info['expression_unresolved'])
        self.assertEqual(len(expr['args']), 2)

    def test_exact_conflict_and_punctuation(self):
        checked, info = verify_proposal(target(project(2)), 'Provide exactly 2.')
        self.assertIsNone(checked['expression'])
        self.assertIn('explicit_exact_bound_conflict', info['leaves'][0]['issues'])
        checked, _ = verify_proposal(target(project(2, 'eq')), 'Provide exactly 2.')
        self.assertIsNotNone(checked['expression'])

    def test_currency_format_and_qualifier_warning(self):
        expr = dict(op='ge', field='turnover_average', value=500000, currency='EUR', window_years=2)
        proposal = dict(type='financial_turnover', scope='company', mandatory='mandatory', expression=expr)
        checked, info = verify_proposal(proposal, 'Average turnover of EUR 500,000.')
        self.assertEqual(checked, proposal)
        self.assertFalse(info['expression_unresolved'])


if __name__ == '__main__':
    unittest.main()
