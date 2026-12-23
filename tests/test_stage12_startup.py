import unittest

from scripts.stage12_run import startup_ready


class StartupGuardTests(unittest.TestCase):
    def test_five_gib_boundary(self):
        threshold = 5 * 1024**3
        self.assertFalse(startup_ready(threshold - 1))
        self.assertTrue(startup_ready(threshold))
