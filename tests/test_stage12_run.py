import unittest
from scripts.stage10_run import resource_stop
from scripts.stage10_run import validate


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.sample = dict(ram_percent=60, available_bytes=5*1024**3,
                           commit_percent=55, gpus=[dict(temperature_c=50)],
                           disk_free_bytes=90*1024**3)

    def test_limits(self):
        self.assertIsNone(resource_stop(self.sample))
        for key, value in [('ram_percent', 80), ('available_bytes', 2*1024**3),
                           ('commit_percent', 80), ('disk_free_bytes', 34*1024**3),
                           ('gpus', [dict(temperature_c=80)])]:
            with self.subTest(key=key):
                self.assertIsNotNone(resource_stop(dict(self.sample, **{key: value})))
