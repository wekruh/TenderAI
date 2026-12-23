import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.stage15_audit import audit


class AuditTests(unittest.TestCase):
    def test_valid_and_prior_hash(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)
            (path / "a.pdf").write_bytes(b"test")
            rows = [{"id": "1", "document": "a.pdf", "procedure": "p", "question": "Q?"}]
            self.assertFalse(audit(rows, path, {"1": {}})["errors"])
            digest = hashlib.sha256(b"test").hexdigest()
            self.assertTrue(audit(rows, path, {"1": {}}, {digest})["errors"])

    def test_duplicate_and_path_escape(self):
        rows = [{"id": "1", "document": "../x.pdf", "procedure": "p", "question": "Q?"}] * 2
        with TemporaryDirectory() as folder:
            errors = audit(rows, folder, {"2": {}})["errors"]
        self.assertTrue(any("duplicate" in e for e in errors))
        self.assertTrue(any("Invalid PDF" in e for e in errors))
        self.assertTrue(any("Reference IDs" in e for e in errors))
