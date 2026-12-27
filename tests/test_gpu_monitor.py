import os
import subprocess
import sys
import time
import unittest
from datetime import timedelta
from types import SimpleNamespace
from unittest import mock

from scripts import monitor_gpu_job
from scripts.monitor_gpu_job import DEADLINE, GIB, WindowsJob, stop_reason


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.sample = {'gpus': [{'temperature_c': 84}], 'ram_percent': 90,
                       'disk_free_bytes': 35 * GIB + 1}

    def test_thresholds_fail_closed(self):
        before = DEADLINE - timedelta(seconds=1)
        self.assertIsNone(stop_reason(self.sample, before))
        self.assertEqual(stop_reason(self.sample, DEADLINE), 'deadline')
        self.assertEqual(stop_reason({**self.sample, 'gpus': []}, before), 'missing GPU telemetry')
        self.assertEqual(stop_reason({**self.sample, 'gpus': [{'temperature_c': 85}]}, before), 'GPU temperature')
        self.assertEqual(stop_reason({**self.sample, 'ram_percent': 90.1}, before), 'system RAM')
        self.assertEqual(stop_reason({**self.sample, 'disk_free_bytes': 35 * GIB}, before), 'disk reserve')

    def _telemetry(self, stdout):
        fake = SimpleNamespace(virtual_memory=lambda: SimpleNamespace(percent=50.0))
        with mock.patch.dict(sys.modules, {'psutil': fake}), \
                mock.patch.object(monitor_gpu_job.subprocess, 'run', return_value=SimpleNamespace(stdout=stdout)):
            return monitor_gpu_job.telemetry('.')['gpus']

    def test_decimal_gpu_values_round_up(self):
        # Some NVIDIA drivers report decimals; rounding up keeps the limits strict.
        self.assertEqual(self._telemetry('44.93, 1024, 8188\n'),
                         [{'temperature_c': 45, 'used_mib': 1024, 'total_mib': 8188}])
        self.assertEqual(self._telemetry('84.01, 0, 8188\n')[0]['temperature_c'], 85)

    def test_invalid_gpu_values_still_fail(self):
        for text in ('[N/A], 1024, 8188\n', 'nan, 1024, 8188\n', '0, 1024, 8188\n', ''):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self._telemetry(text)

    @unittest.skipUnless(os.name == 'nt', 'Windows job objects required')
    def test_job_close_terminates_owned_process(self):
        process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        try:
            job = WindowsJob(process)
            job.close()
            process.wait(timeout=10)
            self.assertIsNotNone(process.returncode)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
