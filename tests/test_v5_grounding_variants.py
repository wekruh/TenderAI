import unittest
from scripts import run_v5_grounding_variants as variants
from scripts import run_v5_inference_experiment as runner


class GroundingVariantTests(unittest.TestCase):
    def setUp(self):
        self.messages_for = runner.messages_for
        self.identify = runner.IDENTIFY

    def tearDown(self):
        runner.messages_for = self.messages_for
        runner.IDENTIFY = self.identify

    def test_numeric_extraction_only(self):
        variants.configure('numeric')
        messages = runner.messages_for('F', [
            {'role': 'system', 'content': 'system'},
            {'role': 'user', 'content': 'excerpt'}])
        self.assertIn(variants.EXTRACTION, messages[0]['content'])
        self.assertEqual(runner.IDENTIFY, self.identify)

    def test_coverage_identification_only(self):
        variants.configure('coverage')
        messages = runner.messages_for('F', [
            {'role': 'system', 'content': 'system'},
            {'role': 'user', 'content': 'excerpt'}])
        self.assertNotIn(variants.REVIEW, messages[0]['content'])
        self.assertIn(variants.IDENTIFICATION, runner.IDENTIFY)

    def test_review_extraction_only(self):
        variants.configure('review')
        messages = runner.messages_for('F', [
            {'role': 'system', 'content': 'system'},
            {'role': 'user', 'content': 'excerpt'}])
        self.assertIn(variants.REVIEW, messages[0]['content'])
        self.assertEqual(runner.IDENTIFY, self.identify)
