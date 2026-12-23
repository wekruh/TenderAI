import os
from pathlib import Path
import subprocess
import sys
import unittest


class DoclingGuardTests(unittest.TestCase):
    def test_worker_requires_monitor(self):
        env = os.environ.copy()
        env.pop("TENDERAI_STAGE11_MONITORED", None)
        result = subprocess.run(
            [sys.executable, "scripts/stage11_docling.py", "--pdf", "missing.pdf",
             "--page", "1", "--output", "missing.json"],
            env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Monitored worker required", result.stderr)

    def test_batch_requires_monitor(self):
        env = os.environ.copy()
        env.pop("TENDERAI_STAGE11_MONITORED", None)
        result = subprocess.run(
            [sys.executable, "scripts/stage11_docling_batch.py", "--pdf", "missing.pdf",
             "--pages", "1", "--output", "."], env=env, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Monitored worker required", result.stderr)


if __name__ == "__main__":
    unittest.main()
