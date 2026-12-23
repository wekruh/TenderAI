import unittest

from core.generation.answer import _answer_shape, expand_selected_passage


class AnswerContextTests(unittest.TestCase):
    def test_conditional_when(self):
        self.assertTrue(_answer_shape(
            "When must the form be submitted?",
            "If the law requires publication, the tenderer shall submit the form."))
        self.assertFalse(_answer_shape(
            "When must the form be submitted?", "The form contains the name."))

    def test_explicit_elaboration_keeps_source_page(self):
        selected = {"document": "doc", "page": 3, "text": "Experience is required."}
        hits = [{"document_id": "hash", "page": 3, "context":
                 "Experience is required. More specifically, similar services must "
                 "have been delivered within five years. Another criterion applies."}]
        expanded = expand_selected_passage("What experience is required?", selected, hits,
                                           {"hash": "doc"})
        self.assertIn("within five years", expanded["text"])
        self.assertNotIn("Another criterion", expanded["text"])
        self.assertEqual(selected["text"], "Experience is required.")

    def test_unrelated_following_sentence_not_added(self):
        selected = {"document": "doc", "page": 1, "text": "A form is required."}
        hits = [{"document_id": "hash", "page": 1, "context":
                 "A form is required. The authority publishes its address online."}]
        self.assertEqual(expand_selected_passage("What form is required?", selected, hits,
                                                 {"hash": "doc"}), selected)
