import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.grounded_qa import combined_base, generate_combined_answer


class CombinedQATest(unittest.TestCase):
    def test_unprepared_base_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):
                combined_base(folder)
            (Path(folder) / 'reshard_manifest.json').write_text('{}', encoding='utf8')
            with self.assertRaises(ValueError):
                combined_base(folder)

    @patch('app.grounded_qa.generate_b')
    @patch('app.grounded_qa.generate_answer')
    def test_preserves_supported_a(self, a, b):
        a.return_value = {'insufficient': False, 'unsupported': False, 'valid_citations': [('doc', 1)]}
        self.assertIs(generate_combined_answer(None, 'What is required?', [{'procedure_id': 'P'}]), a.return_value)
        b.assert_not_called()

    @patch('app.grounded_qa.generate_c_plus')
    @patch('app.grounded_qa.generate_b')
    @patch('app.grounded_qa.generate_answer')
    def test_fallback_uses_five_hits(self, a, b, c):
        a.return_value = {'insufficient': True, 'unsupported': True}
        hits = [{'procedure_id': 'P'}] * 7
        result = generate_combined_answer(None, 'What is required?', hits)
        self.assertIs(result, c.return_value)
        self.assertEqual(len(a.call_args.args[2]), 5)
        self.assertEqual(len(b.call_args.args[2]), 5)
        self.assertEqual(len(c.call_args.args[2]), 5)

    @patch('app.grounded_qa.generate_b')
    @patch('app.grounded_qa.generate_answer')
    def test_no_single_window_for_comparisons(self, a, b):
        a.return_value = {'insufficient': True, 'unsupported': True}
        for question, hits in [('Compare P and Q', [{'procedure_id': 'P'}]),
                               ('What differs?', [{'procedure_id': 'P'}, {'procedure_id': 'Q'}])]:
            self.assertIs(generate_combined_answer(None, question, hits), a.return_value)
        b.assert_not_called()
