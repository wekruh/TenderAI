import hashlib
import tempfile
import unittest
from pathlib import Path

from scripts.check_demo_qa_sources import verify


class DemoSourceTests(unittest.TestCase):
    def test_valid_and_invalid_source(self):
        from pypdf import PdfWriter

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=100, height=100)
            writer.write(path)
            question = {"id": "q", "file": str(path),
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            self.assertEqual(verify([question], [{"id": "q", "page": 1}]), (1, 1))
            with self.assertRaises(ValueError):
                verify([question], [{"id": "q", "page": 2}])
            with self.assertRaises(ValueError):
                verify([{**question, "sha256": "invalid"}], [{"id": "q", "page": 1}])
            with self.assertRaises(ValueError):
                verify([question, question], [{"id": "q", "page": 1}])
