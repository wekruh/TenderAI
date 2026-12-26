import contextlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import launch_offline_demo as launcher


class DemoStartupTests(unittest.TestCase):
    def setUp(self):
        deadline = patch.object(launcher.monitor, "DEADLINE", launcher.monitor.DEADLINE)
        deadline.start()
        self.addCleanup(deadline.stop)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.state = root / "state"
        self.base = root / launcher.REVISION
        self.adapter = root / "adapter"
        self.embedding = root / "embedding"
        for path in (
            self.state / "data/processed/tenderai.sqlite",
            self.state / "data/processed/chroma/chroma.sqlite3",
            self.base / "config.json",
            self.base / "model.safetensors.index.json",
            self.adapter / "adapter_config.json",
            self.adapter / "adapter_model.safetensors",
            self.embedding / "config.json",
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.args = ["launch_offline_demo", "--state", str(self.state),
                     "--base", str(self.base), "--adapter", str(self.adapter),
                     "--embedding", str(self.embedding)]
        self.sample = dict(ram_percent=60, available_bytes=4 * 1024**3,
                           commit_percent=50, gpus=[dict(temperature_c=50)],
                           disk_free_bytes=40 * 1024**3)

    def test_launches_with_low_available_ram_and_high_usage(self):
        sample = dict(self.sample, available_bytes=1024**3, ram_percent=95)
        with patch.object(sys, "argv", self.args), \
             patch.object(launcher, "resource_sample", return_value=sample), \
             patch.object(launcher.subprocess, "call", return_value=0) as launch:
            self.assertEqual(launcher.main(), 0)
        launch.assert_called_once()
        monitor_code = launch.call_args.args[0][2]
        self.assertIn("from scripts.launch_offline_demo import demo_resource_stop", monitor_code)
        self.assertIn("else demo_resource_stop(sample)", monitor_code)
        compile(monitor_code, "<demo monitor>", "exec")

    def test_resource_limits_still_prevent_launch(self):
        for field, value, reason in (
            ("available_bytes", 1024**3 - 1, "physical RAM reserve"),
            ("commit_percent", 80, "commit reserve"),
            ("disk_free_bytes", 35 * 1024**3 - 1, "disk reserve"),
            ("gpus", [dict(temperature_c=80)], "GPU temperature"),
        ):
            with self.subTest(field=field):
                sample = dict(self.sample, **{field: value})
                output = io.StringIO()
                with patch.object(sys, "argv", self.args), \
                     patch.object(launcher, "resource_sample", return_value=sample), \
                     patch.object(launcher.subprocess, "call") as launch, \
                     contextlib.redirect_stderr(output), self.assertRaises(SystemExit) as error:
                    launcher.main()
                self.assertEqual(error.exception.code, 2)
                self.assertIn(reason, output.getvalue())
                launch.assert_not_called()

    def test_demo_and_experiment_ram_limits_are_independent(self):
        sample = dict(self.sample, available_bytes=2 * 1024**3, ram_percent=85)
        self.assertIsNone(launcher.demo_resource_stop(sample))
        self.assertEqual(launcher.resource_stop(sample), "physical RAM reserve")
