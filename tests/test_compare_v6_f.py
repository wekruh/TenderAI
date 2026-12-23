import json
import tempfile
import unittest
from pathlib import Path

from scripts.compare_v6_f import compare


class CompareV6Tests(unittest.TestCase):
    def test_rejects_mismatched_references(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.jsonl', Path(directory) / 'b.jsonl'
            a.write_text(json.dumps({'id': '1', 'reference': {'x': 1}}) + '\n', encoding='utf-8')
            b.write_text(json.dumps({'id': '1', 'reference': {'x': 2}}) + '\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Reference mismatch'):
                compare(a, b)

    def test_rejects_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / 'a.jsonl', Path(directory) / 'b.jsonl'
            a.write_text('{"id":"1"}\n{"id":"1"}\n', encoding='utf-8')
            b.write_text('{"id":"1"}\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Duplicate'):
                compare(a, b)
