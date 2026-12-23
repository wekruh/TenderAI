import unittest
from datetime import datetime, timezone, timedelta
from scripts import monitor_gpu_job as monitor
from scripts.stage1_diagnosis import strict_stop


class Stage1GuardTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        monitor.DEADLINE = self.now + timedelta(minutes=5)
        self.sample = {"gpus": [{"temperature_c": 84}], "ram_percent": 89.9,
                       "disk_free_bytes": 40 * 1024**3}

    def reason(self):
        return strict_stop(self.sample, self.now, monitor.stop_reason)

    def test_healthy(self):
        self.assertIsNone(self.reason())

    def test_ram_boundary(self):
        self.sample["ram_percent"] = 90
        self.assertEqual(self.reason(), "system RAM")

    def test_temperature_boundary(self):
        self.sample["gpus"][0]["temperature_c"] = 85
        self.assertEqual(self.reason(), "GPU temperature")

    def test_missing_gpu(self):
        self.sample["gpus"] = []
        self.assertEqual(self.reason(), "missing GPU telemetry")

    def test_disk_reserve(self):
        self.sample["disk_free_bytes"] = 29 * 1024**3
        self.assertEqual(self.reason(), "disk reserve")


if __name__ == "__main__":
    unittest.main()
