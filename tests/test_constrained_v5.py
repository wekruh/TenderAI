"""CPU checks for the optional V5 constrained decoder."""
import importlib.util
import json
import unittest

from finetune.constrained_v5 import extraction_json_schema
from finetune.schema import FIELDS, TYPES


class ConstraintSchemaTests(unittest.TestCase):
    def test_vocabulary_and_null(self):
        schema = extraction_json_schema()
        self.assertEqual(schema['properties']['type']['enum'], TYPES)
        self.assertEqual(schema['required'], ['type', 'scope', 'mandatory', 'expression'])
        branches = schema['$defs']['expression']['anyOf']
        self.assertEqual(len(branches), len(FIELDS) + 2)
        self.assertIn({'type': 'null'}, schema['properties']['expression']['anyOf'])
        for branch in branches[:len(FIELDS)]:
            field = branch['properties']['field']['enum'][0]
            self.assertFalse(branch['additionalProperties'])
            self.assertEqual(set(branch['properties']) - {'op', 'field', 'value'},
                             set(FIELDS[field][1]))


@unittest.skipUnless(importlib.util.find_spec('xgrammar'), 'optional xgrammar unavailable')
class GrammarTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import xgrammar as xgr
        cls.xgr = xgr
        info = xgr.TokenizerInfo([bytes([i]) for i in range(256)] + [b'<eos>'],
                                 stop_token_ids=[256])
        cls.grammar = xgr.GrammarCompiler(info, max_threads=2).compile_json_schema(
            extraction_json_schema())

    def accepts(self, obj):
        matcher = self.xgr.GrammarMatcher(self.grammar)
        return matcher.accept_string(json.dumps(obj)) and matcher.is_completed()

    def test_null_and_recursive_conditions(self):
        root = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        self.assertTrue(self.accepts(root))
        root['expression'] = {'op': 'and', 'args': [
            {'op': 'ge', 'field': 'staff_count', 'value': 2, 'role': 'engineer'},
            {'op': 'not', 'arg': {'op': 'eq', 'field': 'trade_register', 'value': True}},
        ]}
        self.assertTrue(self.accepts(root))

    def test_invalid_type_and_missing_keys(self):
        root = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear',
                'expression': {'op': 'ge', 'field': 'staff_count', 'value': 'two'}}
        self.assertFalse(self.accepts(root))
        root['expression'] = None
        del root['mandatory']
        self.assertFalse(self.accepts(root))
