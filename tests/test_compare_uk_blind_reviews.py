import json
import unittest

from scripts.compare_uk_blind_reviews import atomic_targets, choose


class BlindComparisonTests(unittest.TestCase):
    def test_only_conjunctions_are_split(self):
        a, b = {'op': 'eq', 'field': 'trade_register', 'value': True}, {'op': 'eq', 'field': 'trade_register', 'value': False}
        base = {'type': 'legal_status', 'scope': 'company', 'mandatory': 'mandatory'}
        self.assertEqual(len(list(atomic_targets({**base, 'expression': {'op': 'and', 'args': [a, b]}}))), 2)
        self.assertEqual(len(list(atomic_targets({**base, 'expression': {'op': 'or', 'args': [a, b]}}))), 1)

    def test_only_common_targets_and_no_unsupported_ratio_period(self):
        ratio = {'type': 'financial_ratio', 'scope': 'company', 'mandatory': 'mandatory',
                 'expression': {'op': 'ge', 'field': 'current_ratio', 'value': 1}}
        legal = {'type': 'legal_status', 'scope': 'company', 'mandatory': 'mandatory',
                 'expression': {'op': 'eq', 'field': 'trade_register', 'value': True}}
        rk, lk = json.dumps(ratio, sort_keys=True), json.dumps(legal, sort_keys=True)
        sources = {'r': {'text': 'Current ratio 1 in each of the last two years.'},
                   'l': {'text': 'The bidder must be on the trade register.'},
                   'x': {'text': 'A source with one proposal.'}}
        a = {'r': {rk: {'target': ratio, 'evidence': 'Current ratio 1'}},
             'l': {lk: {'target': legal, 'evidence': 'trade register'}}, 'x': {lk: {'target': legal, 'evidence': 'source'}}}
        b = {'r': a['r'], 'l': a['l'], 'x': {}}
        _, selected = choose(sources, a, b, 24)
        self.assertEqual([ident for ident, _ in selected], ['l'])
