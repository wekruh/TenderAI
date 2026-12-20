import tempfile
import unittest
from pathlib import Path

from scripts.stage7_run import validate_questions


class Stage7InputTests(unittest.TestCase):
    def test_unique_ids_and_local_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "source.pdf").write_bytes(b"%PDF-")
            row = dict(id="1", question="When?", procedure="P", document="source.pdf")
            validate_questions([row], directory)
            with self.assertRaises(ValueError):
                validate_questions([row, row], directory)
            with self.assertRaises(ValueError):
                validate_questions([dict(row, document="../source.pdf")], directory)
            with self.assertRaises(FileNotFoundError):
                validate_questions([dict(row, document="missing.pdf")], directory)
