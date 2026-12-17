import os
import subprocess
import sys
import time
import unittest
from datetime import timedelta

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
