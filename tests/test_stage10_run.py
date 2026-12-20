import tempfile
from pathlib import Path
import unittest
from scripts.stage10_run import validate


class Stage10RunnerTests(unittest.TestCase):
    def test_valid_input(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            (work / "a.pdf").write_bytes(b"test")
            validate([dict(id="1", document="a.pdf", procedure="p", question="What?")], work)

    def test_traversal_and_duplicate_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            work = Path(folder)
            row = dict(id="1", document="../a.pdf", procedure="p", question="What?")
            with self.assertRaises(ValueError):
                validate([row], work)
            with self.assertRaises(ValueError):
                validate([row, row], work)


if __name__ == "__main__":
    unittest.main()
