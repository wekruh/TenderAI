import unittest
from unittest.mock import Mock
from app.stage12_answer import answer_question


class AnswerTests(unittest.TestCase):
    def test_fallback(self):
        baseline = {"answer": "Original", "sources": [{"page": 1}]}
        result = answer_question("Question", [], baseline, Mock())
        self.assertEqual(result["answer"], "Original")
        self.assertEqual(result["route"], "cplus")

    def test_mixed_scope(self):
        model = Mock()
        result = answer_question("Question", [{"document_id": "a"}, {"document_id": "b"}],
                                 {"answer": "Original"}, model)
        self.assertEqual(result["fallback_reason"], "mixed_scope")
        model.chat.assert_not_called()


if __name__ == "__main__":
    unittest.main()
