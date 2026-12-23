"""Offline tests for V5 integrity and progression gates."""
import hashlib
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch

from finetune import training_state_v5 as state


class V5StateTests(unittest.TestCase):
    def test_snapshot_checks_each_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'tokenizer.json').write_bytes(b'abc')
            expected = hashlib.sha256(b'abc').hexdigest()
            with patch.object(state, 'SNAPSHOT_HASHES', {'tokenizer.json': expected}):
                state.verify_snapshot(root)
                (root / 'tokenizer.json').write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'tokenizer.json'):
                    state.verify_snapshot(root)

    def test_data_is_exact_v4(self):
        root = pathlib.Path(__file__).resolve().parents[1] / 'data/finetune/v4'
        files = {s: root / (s + '.jsonl') for s in state.DATA_HASHES}
        raw = {s: [None] * count for s, (_, count) in state.DATA_HASHES.items()}
        state.verify_data(files, raw)
        raw['train'].pop()
        with self.assertRaisesRegex(ValueError, 'train'):
            state.verify_data(files, raw)

    def test_gate_checks_matching_spec_loss_and_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            spec = {'stage': 'full', 'epochs': 2, 'limit': None, 'model': 'pinned'}
            prior = {**spec, 'stage': 'pilot', 'epochs': 1, 'limit': 64}
            info = {'spec': prior, 'train_loss': 1.2, 'validation_loss': 1.3, 'best_metric': 1.3}
            (root / 'run_info.json').write_text(json.dumps(info))
            with self.assertRaisesRegex(ValueError, 'missing adapter'):
                state.verify_gate(root, 'pilot', spec)
            adapter = root / 'adapter'
            adapter.mkdir()
            (adapter / 'adapter_config.json').write_text('{}')
            (adapter / 'adapter_model.safetensors').write_bytes(b'weights')
            state.verify_gate(root, 'pilot', spec)
            with self.assertRaisesRegex(ValueError, 'mismatch'):
                state.verify_gate(root, 'pilot', {**spec, 'model': 'other'})
            info['best_metric'] = float('nan')
            (root / 'run_info.json').write_text(json.dumps(info))
            with self.assertRaisesRegex(ValueError, 'non-finite'):
                state.verify_gate(root, 'pilot', spec)

    def test_missing_gate_rejected(self):
        with self.assertRaisesRegex(ValueError, 'required'):
            state.verify_gate(None, 'smoke', {})

    def test_license_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / 'LICENSE').write_text('research license')
            adapter = root / 'adapter'
            adapter.mkdir()
            state.export_license(root, adapter)
            self.assertEqual((adapter / 'LICENSE').read_text(), 'research license')
            self.assertIn('Improved using Qwen', (adapter / 'NOTICE').read_text())
