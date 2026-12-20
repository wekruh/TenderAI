import unittest
from scripts.stage8_replay import screen_record


class Stage8ReplayTests(unittest.TestCase):
    def test_rejected_binding_stays_rejected(self):
        row = {"stage8": {"accepted": False, "reason": "missing_id"}, "evidence": []}
        self.assertEqual(screen_record(row)["reason"], "missing_id")

    def test_unsupported_price_rejected(self):
        row = {"stage8": {"accepted": True}, "answer": "The fee is £7.",
               "requested_id": "E1", "evidence": [{"id": "E1", "text": "7 cuts per year."}]}
        self.assertFalse(screen_record(row)["accepted"])


if __name__ == "__main__":
    unittest.main()
