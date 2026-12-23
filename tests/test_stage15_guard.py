import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from scripts.stage15_guard import stop_reason


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(available_bytes=5 * 1024**3, ram_percent=60,
                           commit_percent=50, disk_free_bytes=40 * 1024**3,
                           gpus=[dict(temperature_c=50)])

    def test_safe(self):
        self.assertIsNone(stop_reason(self.sample, None))

    def test_boundaries(self):
        for field, value in [("available_bytes", 3 * 1024**3), ("ram_percent", 80),
                             ("commit_percent", 80), ("disk_free_bytes", 35 * 1024**3 - 1),
                             ("gpus", [dict(temperature_c=80)])]:
            with self.subTest(field=field):
                self.assertIsNotNone(stop_reason({**self.sample, field: value}, None))

    def test_missing_telemetry_fails(self):
        with self.assertRaises(KeyError):
            stop_reason({}, None)

    def test_expired_deadline(self):
        now = datetime.now(timezone.utc)
        with patch("scripts.stage15_guard.monitor.DEADLINE", now):
            self.assertEqual(stop_reason(self.sample, now), "deadline")
