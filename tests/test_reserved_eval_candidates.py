import hashlib
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.build_reserved_eval_candidates import build_candidates, shingles


class ReservedEvalCandidateTests(unittest.TestCase):
    def test_screen_is_case_and_space_normalized(self):
        self.assertEqual(shingles('A b C d E f'), shingles('a  b c d e f'))
        self.assertFalse(shingles('short text'))

    def test_source_hash_and_quarantine(self):
        page = types.SimpleNamespace(extract_text=lambda: 'At least five years of experience required.')
        reader = types.SimpleNamespace(PdfReader=lambda _: types.SimpleNamespace(pages=[page]))
        with tempfile.TemporaryDirectory() as tmp, patch.dict('sys.modules', {'pypdf': reader}):
            path = Path(tmp) / 'notice.pdf'
            path.write_bytes(b'fixture')
            manifest = [{'file': path.name, 'sha256': hashlib.sha256(b'fixture').hexdigest(),
                         'procedure': 'P', 'url': 'https://example.org/notice'}]
            specs = [[path.name, 1, 'At least five', 'experience required.', 'experience', 'ge', '5 years', '']]
            rows = build_candidates(specs, manifest, path.parent, [('train', shingles(page.extract_text()))])
            self.assertEqual(len(rows), 1)
            self.assertTrue(rows[0]['screen']['flag'])
            self.assertFalse(rows[0]['training_approved'])
            self.assertFalse(rows[0]['rights_cleared'])
            self.assertEqual(rows[0]['review_status'], 'pending_human')
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                build_candidates(specs, manifest, path.parent, [])


if __name__ == '__main__':
    unittest.main()
