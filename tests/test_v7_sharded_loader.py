import json
import tempfile
import unittest
from pathlib import Path

from finetune.load_v7_sharded import verify_v7_derived
from finetune.model_v7_snapshot import REVISION, SNAPSHOT_HASHES
from finetune.reshard_v7 import SMALL_FILES, prepare
from finetune.training_state_v5 import digest


class ShardedLoaderTests(unittest.TestCase):
    def test_rejects_existing_output(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                prepare(Path(temp) / REVISION, Path(temp))

    def test_verifies_files_and_rejects_missing_or_changed_shards(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / REVISION
            path.mkdir()
            for name in SMALL_FILES:
                (path / name).write_text('test', encoding='utf8')
            (path / 'model.safetensors.index.json').write_text(
                json.dumps({'weight_map': {'weight': 'model-1.safetensors'}}), encoding='utf8')
            (path / 'model-1.safetensors').write_bytes(b'test')
            files = {p.name: digest(p) for p in path.iterdir()}
            manifest = {'files': files, 'source_revision': REVISION,
                        'source_index_sha256': SNAPSHOT_HASHES['model.safetensors.index.json'],
                        'exact_tensor_comparison': True}
            target = path / 'reshard_manifest.json'
            target.write_text(json.dumps(manifest), encoding='utf8')
            self.assertEqual(verify_v7_derived(path)['source_revision'], REVISION)
            files.pop('model-1.safetensors')
            target.write_text(json.dumps(manifest), encoding='utf8')
            with self.assertRaises(ValueError):
                verify_v7_derived(path)
            files['model-1.safetensors'] = digest(path / 'model-1.safetensors')
            target.write_text(json.dumps(manifest), encoding='utf8')
            (path / 'model-1.safetensors').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify_v7_derived(path)

    def test_rejects_unverified_source(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / REVISION
            path.mkdir()
            # Source verification occurs before creating the output.
            output = Path(temp) / 'out' / REVISION
            try:
                prepare(path, output)
            except (ValueError, ImportError):
                pass
            else:
                self.fail('Unverified source accepted')
            self.assertFalse(output.exists())
