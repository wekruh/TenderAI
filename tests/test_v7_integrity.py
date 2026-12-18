import hashlib
from pathlib import Path
import tempfile
import unittest
from scripts.reserve_v7_heldout import SELECTED, reserve, normalize_procedure


class HoldoutTests(unittest.TestCase):
    def test_requires_unique_verified_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            rows = []
            for i, name in enumerate(SELECTED):
                data = str(i).encode()
                (root / name).write_bytes(data)
                rows.append({'local_file': name, 'sha256': hashlib.sha256(data).hexdigest(),
                             'procedure_hint': f'P/{i}', 'known_procedure': False,
                             'duplicate_hash': False, 'final_url': 'https://example.org',
                             'pages': 1})
            self.assertEqual(len(reserve(rows, root)), 5)
            rows[1]['procedure_hint'] = rows[0]['procedure_hint']
            with self.assertRaises(ValueError):
                reserve(rows, root)

    def test_normalization(self):
        self.assertEqual(normalize_procedure('EUSPA/OP/18/26'), normalize_procedure('EUSPA-OP-18-26'))
