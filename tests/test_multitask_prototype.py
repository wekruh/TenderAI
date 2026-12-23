import json
import unittest
from collections import Counter

from finetune.multitask_prototype import (
    generate_row, generate_training_candidates, literal_anchor,
)
from finetune.schema_v2 import validate_target_v2


def row(text, expression):
    target = {'type': 'financial_turnover', 'scope': 'company',
              'mandatory': 'mandatory', 'expression': expression}
    return {'metadata': {'origin': 'synthetic_template'}, 'messages': [
        {'role': 'system', 'content': ''},
        {'role': 'user', 'content': 'Excerpt:\n' + text},
        {'role': 'assistant', 'content': json.dumps(target)},
    ]}


class MultiTaskPrototypeTests(unittest.TestCase):
    def test_literal_anchors_are_unique_and_exact(self):
        self.assertEqual(literal_anchor('At least 5,000 EUR.', 5000), (9, 14))
        self.assertIsNone(literal_anchor('5,000 or 5,000', 5000))
        self.assertIsNone(literal_anchor('five years', 5))
        self.assertIsNone(literal_anchor('true', True))
        self.assertIsNone(literal_anchor('ABC ABC', 'ABC'))

    def test_tasks_preserve_logic_and_provenance(self):
        expr = {'op': 'or', 'args': [
            {'op': 'ge', 'field': 'turnover_average', 'value': 5000, 'currency': 'EUR'},
            {'op': 'ge', 'field': 'turnover_average', 'value': 9000, 'currency': 'EUR'}]}
        tasks = generate_row(row('At least 5,000 EUR or 9,000 EUR.', expr))
        self.assertEqual(Counter(t['task'] for t in tasks),
                         {'classification': 1, 'value_span': 2, 'atom': 2, 'composition': 1})
        composed = tasks[-1]['output']
        self.assertEqual(composed['expression']['op'], 'or')
        self.assertFalse(validate_target_v2(composed))
        self.assertTrue(all(not t['training_approved'] for t in tasks))
        for t in tasks:
            if t['task'] == 'value_span':
                o = t['output']
                self.assertEqual(t['text'][o['start']:o['end']], o['quote'])

    def test_missing_values_do_not_create_negative_labels(self):
        expr = {'op': 'ge', 'field': 'turnover_average', 'value': 5000}
        self.assertEqual([t['task'] for t in generate_row(row('No amount stated.', expr))],
                         ['classification'])
        self.assertEqual([t['task'] for t in generate_row(row('No condition.', None))],
                         ['classification'])

    def test_rejects_real_and_invalid_rows(self):
        r = row('Text', None)
        r['metadata']['origin'] = 'real'
        with self.assertRaises(ValueError):
            generate_row(r)
        r = row('Text', None)
        r['messages'][1]['content'] = 'missing prefix'
        with self.assertRaises(ValueError):
            generate_row(r)

    def test_frozen_train_split_candidates(self):
        counts = Counter()
        for task in generate_training_candidates():
            counts[task['task']] += 1
            self.assertFalse(task['training_approved'])
        self.assertEqual(counts, {'classification': 2010, 'value_span': 1630,
                                  'atom': 1630, 'composition': 1329})


if __name__ == '__main__':
    unittest.main()
