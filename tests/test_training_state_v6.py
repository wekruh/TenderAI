"""Synthetic fixtures for the V6-A corpus integrity gate."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from finetune import training_state_v6 as state


class V6CorpusTests(unittest.TestCase):
    def fixture(self, root, real=False):
        splits = {}
        for split, count in (('train', 2500), ('valid', 100)):
            rows = []
            for i in range(count):
                legacy = split == 'train' and i < 1250
                rows.append({'metadata': {
                    'origin': 'real_document' if real and i == 0 else
                              'synthetic_template' if legacy else 'synthetic_v6_authored',
                    'v6_origin': 'legacy_v4_train' if legacy else 'new_v6',
                    'procedure': f'SYN-{split}-{i}'}})
            path = root / f'{split}.jsonl'
            path.write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
            splits[split] = {'count': count, 'sha256': state.digest(path)}
        manifest = {'version': 6, 'experiment': 'V6-A', 'old_train_sha256': state.MANIFEST_OLD_TRAIN_SHA256,
                    'origins': {'legacy_v4_train': 1250, 'new_v6': 1350}, 'splits': splits}
        path = root / 'manifest.json'
        path.write_text(json.dumps(manifest), encoding='utf-8')
        return hashlib.sha256(path.read_bytes()).hexdigest()

    def test_pinned_manifest_and_file_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sha = self.fixture(root)
            with patch.object(state, 'V6A_MANIFEST_SHA256', sha):
                self.assertEqual(set(state.verify_corpus(root, sha)), {'train', 'valid'})
                with self.assertRaises(ValueError):
                    state.verify_corpus(root, '0' * 64)
                (root / 'train.jsonl').write_text('{}', encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'hash mismatch'):
                    state.verify_corpus(root, sha)

    def test_real_origin_rejected_even_with_matching_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sha = self.fixture(root, real=True)
            with patch.object(state, 'V6A_MANIFEST_SHA256', sha):
                with self.assertRaisesRegex(ValueError, 'Real or unknown'):
                    state.verify_corpus(root, sha)
