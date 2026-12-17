import hashlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.evaluate_real_extraction_v5 import REVISION, digest

ROOT = Path(__file__).resolve().parents[1]


class V5EvaluatorTests(unittest.TestCase):
    def test_streamed_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.bin"
            content = b"a" * (1024 * 1024 + 17)
            path.write_bytes(content)
            self.assertEqual(digest(path), hashlib.sha256(content).hexdigest())

    def test_rejects_unpinned_snapshot_before_loading(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts/evaluate_real_extraction_v5.py"),
                 "--model-path", directory, "--adapter", directory,
                 "--out", str(Path(directory) / "out")],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("pinned local 3B snapshot", result.stderr)
            self.assertFalse((Path(directory) / "out").exists())

    def test_revision_is_commit_sha(self):
        self.assertRegex(REVISION, r"^[0-9a-f]{40}$")

    def test_four_bit_requires_cuda(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/evaluate_real_extraction_v5.py'),
             '--model-path', '.', '--base-only', '--device', 'cpu', '--four-bit', '--out', 'unused'],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('--four-bit requires --device cuda', result.stderr)


if __name__ == "__main__":
    unittest.main()
