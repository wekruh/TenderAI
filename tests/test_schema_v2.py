import copy
import unittest

from finetune.schema_v2 import from_v1, to_v1, validate_target_v2


def atom(field='staff_count', value=2, **qualifiers):
    return {'op': 'ge', 'field': field, 'value': value, 'qualifiers': qualifiers, 'evidence': ['s1']}


def target(expr):
    return {'version': 2, 'type': 'staff_experience', 'scope': 'staff',
            'mandatory': 'mandatory', 'status': 'supported', 'expression': expr,
            'provenance': [{'id': 's1', 'source': 'notice.pdf', 'procedure': 'P1',
                            'lot': '2', 'version': 'v1', 'page': 4, 'quote': 'at least two'}]}


class SchemaV2Tests(unittest.TestCase):
    def test_nested_conditional_exception_and_qualifiers(self):
        a = atom(role='architect', expertise='cloud', geography='EU', lot='2')
        b = atom('turnover_average', 100, currency='EUR', period='last 3 years',
                 period_basis='financial year', per_period=True)
        c = atom('staff_count', 1, role='lead', obligation='on-site')
        expr = {'op': 'if', 'condition': a,
                'then': {'op': 'exception', 'rule': {'op': 'or', 'args': [b, c]},
                         'unless': {'op': 'not', 'arg': a}}}
        self.assertEqual(validate_target_v2(target(expr)), [])
        with self.assertRaises(ValueError):
            to_v1(target(expr))

    def test_v1_round_trip(self):
        old = {'type': 'financial_turnover', 'scope': 'company', 'mandatory': 'mandatory',
               'expression': {'op': 'or', 'args': [
                   {'op': 'ge', 'field': 'turnover_average', 'value': 100, 'currency': 'EUR', 'window_years': 3},
                   {'op': 'not', 'arg': {'op': 'eq', 'field': 'trade_register', 'value': False}}]}}
        self.assertEqual(to_v1(from_v1(old)), old)
        old['expression'] = None
        self.assertEqual(to_v1(from_v1(old)), old)

    def test_no_silent_provenance_or_status_loss(self):
        old = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        p = target(None)['provenance']
        with self.assertRaises(ValueError):
            to_v1(from_v1(old, p))
        x = from_v1(old)
        x['status'] = 'unsupported'
        with self.assertRaises(ValueError):
            to_v1(x)
        x['expression'] = atom()
        self.assertTrue(validate_target_v2(x))

    def test_invalid_evidence_qualifiers_and_operators(self):
        for mutate in (
            lambda x: x['expression'].update(evidence=['missing']),
            lambda x: x['expression']['qualifiers'].update(per_period='yes'),
            lambda x: x['expression']['qualifiers'].update(unknown='x'),
            lambda x: x['expression'].update(value=True),
            lambda x: x['expression'].update(value=float('nan')),
            lambda x: x.update(training_approved=True),
            lambda x: x['provenance'].append(copy.deepcopy(x['provenance'][0])),
            lambda x: x['provenance'][0].update(page=0),
            lambda x: x.update(expression={'op': 'or', 'args': []}),
            lambda x: x.update(expression={'op': 'if', 'condition': atom()}),
        ):
            x = target(atom())
            mutate(x)
            with self.subTest(x=x):
                self.assertTrue(validate_target_v2(x))

    def test_v2_qualifiers_cannot_be_silently_dropped(self):
        x = target(atom(geography='EU'))
        x['provenance'] = []
        x['expression']['evidence'] = []
        with self.assertRaises(ValueError):
            to_v1(x)


if __name__ == '__main__':
    unittest.main()
