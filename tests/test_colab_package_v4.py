"""Tests for the allowlisted Colab archive builder."""
import json
import pathlib
import tempfile
import unittest
import zipfile

from finetune.schema import messages
from scripts.build_colab_extraction_v4 import (PREFIX, SOURCES, build_archive, safe_source,
                                                validate_splits, verify_archive)


class ColabPackageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name) / 'source'
        self.root.mkdir()
        self.files = {}
        target = {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
        for name, source in SOURCES.items():
            path = self.root / source
            path.parent.mkdir(parents=True, exist_ok=True)
            if name.endswith('.jsonl'):
                split = path.stem
                row = {'messages': messages(f'Synthetic example for {split}.', target),
                       'metadata': {'origin': 'synthetic_template', 'template': split}}
                data = (json.dumps(row) + '\n').encode()
            elif name.endswith('.ipynb'):
                data = json.dumps({'nbformat': 4, 'nbformat_minor': 5, 'metadata': {},
                                   'cells': []}).encode()
            else:
                data = b'# test fixture\n'
            path.write_bytes(data)
            self.files[name] = data

    def test_deterministic_verified_archive_and_no_overwrite(self):
        first = self.root.parent / 'first.zip'
        second = self.root.parent / 'second.zip'
        self.assertEqual(build_archive(self.root, first), {'train': 1, 'valid': 1, 'test_synthetic': 1})
        build_archive(self.root, second)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(verify_archive(first)['train'], 1)
        with self.assertRaises(FileExistsError):
            build_archive(self.root, first)

    def test_rejects_non_synthetic_and_cross_split_overlap(self):
        path = 'data/finetune/v4/valid.jsonl'
        row = json.loads(self.files[path])
        row['metadata']['origin'] = 'real'
        with self.assertRaises(ValueError):
            validate_splits({**self.files, path: json.dumps(row).encode()})
        row['metadata']['origin'] = 'synthetic_template'
        row['messages'][1]['content'] = json.loads(
            self.files['data/finetune/v4/train.jsonl'])['messages'][1]['content']
        with self.assertRaises(ValueError):
            validate_splits({**self.files, path: json.dumps(row).encode()})

    def test_rejects_symlinks_and_path_traversal(self):
        try:
            (self.root / 'link').symlink_to(self.root / 'finetune/train.py')
        except OSError as exc:
            if getattr(exc, 'winerror', None) == 1314:
                self.skipTest('Windows symlink privilege unavailable')
            raise
        for path in ('link', '../source/finetune/train.py', '/etc/passwd'):
            with self.assertRaises(ValueError):
                safe_source(self.root, path)

    def test_rejects_modified_archive(self):
        archive = self.root.parent / 'original.zip'
        changed = self.root.parent / 'changed.zip'
        build_archive(self.root, archive)
        with zipfile.ZipFile(archive) as src, zipfile.ZipFile(changed, 'w') as dst:
            for info in src.infolist():
                data = src.read(info.filename)
                if info.filename == PREFIX + 'finetune/train.py':
                    data += b'# changed\n'
                dst.writestr(info, data)
        with self.assertRaisesRegex(ValueError, 'Checksum'):
            verify_archive(changed)

    def test_rejects_notebook_outputs(self):
        path = self.root / 'finetune/colab_extraction_v4.ipynb'
        path.write_text(json.dumps({'nbformat': 4, 'cells': [
            {'cell_type': 'code', 'execution_count': 1, 'outputs': []}]}))
        with self.assertRaisesRegex(ValueError, 'outputs'):
            build_archive(self.root, self.root.parent / 'bad.zip')


if __name__ == '__main__':
    unittest.main()
