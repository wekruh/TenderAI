import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from finetune.data_v9 import KINDS, pilot_tasks
from finetune.train_v9_pilot import prepare


class PilotDataTests(unittest.TestCase):
    def test_balanced_deterministic_tasks(self):
        a, b = pilot_tasks(2), pilot_tasks(2)
        self.assertEqual(a, b)
        self.assertEqual(Counter(r['metadata']['task'] for r in a), {k: 2 for k in KINDS})
        self.assertTrue(all(r['metadata']['origin'] == 'synthetic_v9_pilot' for r in a))
        with self.assertRaises(ValueError):
            pilot_tasks(9)

    def test_frozen_training_split(self):
        root = Path(__file__).resolve().parents[1]
        data = root / 'data/finetune/v4'
        if not data.is_dir():
            self.skipTest('Synthetic training export unavailable')
        import hashlib
        from finetune.train_v9_pilot import TRAIN_SHA, VALID_SHA
        with TemporaryDirectory() as directory:
            normalized = Path(directory)
            for name, sha in [('train.jsonl', TRAIN_SHA), ('valid.jsonl', VALID_SHA)]:
                content = (data / name).read_bytes().replace(b'\r\n', b'\n')
                self.assertEqual(hashlib.sha256(content).hexdigest(), sha)
                (normalized / name).write_bytes(content)
            train, valid = prepare(normalized)
        self.assertEqual(len(train), 64)
        self.assertEqual(len(valid), 46)


if __name__ == '__main__':
    unittest.main()
