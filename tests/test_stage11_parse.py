import unittest
from scripts.stage10_run import resource_stop


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(ram_percent=60, available_bytes=5*1024**3,
                           commit_percent=50, gpus=[dict(temperature_c=50)],
                           disk_free_bytes=90*1024**3)

    def test_safe(self):
        self.assertIsNone(resource_stop(self.sample))

    def test_boundaries(self):
        for key, value in [("ram_percent", 80), ("available_bytes", 3*1024**3-1),
                           ("commit_percent", 80), ("gpus", [dict(temperature_c=80)]),
                           ("disk_free_bytes", 35*1024**3-1)]:
            self.assertIsNotNone(resource_stop(dict(self.sample, **{key: value})))


if __name__ == "__main__":
    unittest.main()
