import unittest
from scripts.stage5_run import FORMATS, payload_hash


class Stage5Tests(unittest.TestCase):
    def test_hash_stable(self):
        self.assertEqual(payload_hash({"a": 1, "b": 2}), payload_hash({"b": 2, "a": 1}))
        self.assertNotEqual(payload_hash({"a": 1}), payload_hash({"a": 2}))

    def test_three_formats(self):
        self.assertEqual(set(FORMATS), {"A", "B", "C"})
        self.assertIn("[E1]", FORMATS["B"])
        self.assertIn('"citations"', FORMATS["C"])
