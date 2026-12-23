"""Offline checks for the V5 Colab upload and notebook."""
import json
import pathlib
import tempfile
import unittest
import zipfile

from scripts import build_colab_extraction_v5 as package


class ColabV5PackageTests(unittest.TestCase):
    def test_round_trip_and_allowlist(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'project.zip'
            counts = package.build_archive(package.ROOT, path)
            self.assertEqual(counts, {'train': 2010, 'valid': 46, 'test_synthetic': 46})
            self.assertEqual(package.verify_archive(path), counts)
            with zipfile.ZipFile(path) as archive:
                names = archive.namelist()
            self.assertTrue(all(name.startswith(package.PREFIX) for name in names))
            self.assertFalse(any('test_real' in name or '.pdf' in name for name in names))
            with self.assertRaises(FileExistsError):
                package.build_archive(package.ROOT, path)

    def test_tampered_archive_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'project.zip'
            package.build_archive(package.ROOT, path)
            with zipfile.ZipFile(path, 'a') as archive:
                archive.writestr(package.PREFIX + 'unexpected.txt', 'extra')
            with self.assertRaises(ValueError):
                package.verify_archive(path)

    def test_notebook_code_is_clean_and_compiles(self):
        notebook = json.loads((package.ROOT / 'finetune/colab_extraction_v5.ipynb').read_text())
        for index, cell in enumerate(notebook['cells']):
            if cell['cell_type'] == 'code':
                self.assertIsNone(cell['execution_count'])
                self.assertFalse(cell['outputs'])
                compile(''.join(cell['source']), str(index), 'exec')


if __name__ == '__main__':
    unittest.main()
