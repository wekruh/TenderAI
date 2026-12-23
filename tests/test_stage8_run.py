import tempfile
from pathlib import Path
import unittest
from scripts.stage8_run import validate_questions


class Stage8RunnerTests(unittest.TestCase):
    def test_valid_and_unsafe_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "doc.pdf").touch()
            row = dict(id="1", procedure="p", question="q", document="doc.pdf")
            validate_questions([row], root)
            with self.assertRaises(ValueError):
                validate_questions([row, row], root)
            with self.assertRaises(ValueError):
                validate_questions([dict(row, document="../doc.pdf")], root)


if __name__ == "__main__":
    unittest.main()
