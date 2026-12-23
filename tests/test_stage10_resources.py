import unittest
from scripts.stage10_run import resource_stop


class ResourceTests(unittest.TestCase):
    def test_thresholds(self):
        gib = 1024 ** 3
        sample = dict(ram_percent=50, available_bytes=4*gib, commit_percent=50,
                      gpus=[dict(temperature_c=50)], disk_free_bytes=40*gib)
        self.assertIsNone(resource_stop(sample))
        for field, value in [('ram_percent', 80), ('available_bytes', 3*gib-1),
                             ('commit_percent', 80), ('gpus', [dict(temperature_c=80)]),
                             ('disk_free_bytes', 35*gib-1)]:
            self.assertIsNotNone(resource_stop(dict(sample, **{field: value})))
