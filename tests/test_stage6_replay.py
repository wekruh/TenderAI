import unittest
from scripts.stage6_replay import parse_variant


class ReplayParsingTests(unittest.TestCase):
    def test_id(self):
        self.assertEqual(parse_variant("Answer. [E2]", "B"), ("Answer.", "E2"))

    def test_multiple_ids(self):
        self.assertIsNone(parse_variant("Answer [E1] [E2]", "B")[1])

    def test_json(self):
        self.assertEqual(parse_variant('{"answer":"48 months"}', "C"), ("48 months", None))

    def test_bad_json(self):
        self.assertEqual(parse_variant("{bad", "C"), ("", None))

    def test_plain(self):
        self.assertEqual(parse_variant("48 months", "A"), ("48 months", None))


if __name__ == "__main__":
    unittest.main()
