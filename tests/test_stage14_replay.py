import json
import tempfile
import unittest
from pathlib import Path

from scripts.stage14_replay import replay


class ReplayTests(unittest.TestCase):
    def test_preserves_records_and_passes_only_question_answer_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, dest = Path(tmp) / 'in.jsonl', Path(tmp) / 'out.jsonl'
            row = {'id': 'q1', 'question': 'When?', 'hybrid': {'answer': 'Monday'}, 'evidence': [], 'baseline': {'answer': 'Tuesday'}}
            source.write_text(json.dumps(row) + '\n', encoding='utf8')
            calls = []
            def refine(*args):
                calls.append(args)
                return {'answer': 'Monday'}
            self.assertEqual(replay(source, dest, refine), 1)
            result = json.loads(dest.read_text(encoding='utf8'))
            self.assertEqual(calls, [('When?', row['hybrid'], [])])
            self.assertEqual(result['baseline'], row['baseline'])
            self.assertEqual(result['stage14']['answer'], 'Monday')
            with self.assertRaises(FileExistsError):
                replay(source, dest, refine)


if __name__ == '__main__':
    unittest.main()
