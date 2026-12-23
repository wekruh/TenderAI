import unittest

from finetune.schema import validate_target
from scripts.inspect_v6_coverage import propose, segments


class CoverageTests(unittest.TestCase):
    def test_unresolved_multi_topic(self):
        result = propose("The tenderer must demonstrate financial standing and provide evidence of insurance.")
        self.assertIsNotNone(result)
        target, note = result
        self.assertIsNone(target["expression"])
        self.assertEqual(target["type"], "other")
        self.assertFalse(validate_target(target))
        self.assertIn("suggestion", note)

    def test_non_requirement(self):
        self.assertIsNone(propose("The annual turnover is discussed in the introduction."))

    def test_source_segments(self):
        parts = segments("The tenderer must provide evidence of insurance. The tenderer must demonstrate relevant projects.")
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].endswith("insurance."))
