import unittest
from pathlib import Path

from scripts.run_v5_inference_experiment import (
    demonstrations, messages_for, strict_json, verified_spans,
)


class ExperimentTests(unittest.TestCase):
    def test_strict_json(self):
        self.assertTrue(strict_json('{"x": 1}'))
        self.assertFalse(strict_json('text {"x": 1}'))
        self.assertFalse(strict_json('[]'))

    def test_verbatim_spans_only(self):
        self.assertEqual(verified_spans('["minimum", "invented", "minimum"]', 'The minimum is 5'), ['minimum'])
        self.assertEqual(verified_spans('invalid', 'text'), [])

    def test_messages_are_not_mutated(self):
        original = [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'Excerpt:\\ntext'}]
        improved = messages_for('B', original)
        self.assertEqual(original[0]['content'], 'system')
        self.assertNotEqual(improved[0]['content'], 'system')

    def test_demonstrations_are_training_only(self):
        root = Path(__file__).resolve().parents[1]
        demos = demonstrations(root / 'data/finetune/v4/train.jsonl')
        self.assertEqual(len(demos), 2)
        import json
        self.assertEqual(json.loads(demos[1]['messages'][-1]['content'])['expression']['op'], 'or')

    def test_combinations_include_grounding_and_spans(self):
        original = [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'Excerpt'}]
        for method in ('F', 'G', 'H'):
            messages = messages_for(method, original, spans=['Excerpt'])
            self.assertIn('Verified verbatim', messages[-1]['content'])
            self.assertEqual(messages[0]['content'] != 'system', method in ('G', 'H'))

    def test_precision_instruction_keeps_original_and_spans(self):
        original = [{'role': 'system', 'content': 'system'}, {'role': 'user', 'content': 'Excerpt'}]
        messages = messages_for('I', original, spans=['Excerpt'])
        self.assertIn('unsupported assumptions', messages[0]['content'])
        self.assertIn('Verified verbatim', messages[1]['content'])
        self.assertEqual(original[0]['content'], 'system')
