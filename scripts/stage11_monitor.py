"""Run one Stage 11 owned job with Stage 10 resource limits."""
import sys
import time
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import monitor_gpu_job as monitor
from scripts.stage10_run import resource_sample, resource_stop

if __name__ == "__main__":
    original_sample, original_stop = monitor.telemetry, monitor.stop_reason
    monitor.telemetry = lambda disk: resource_sample(original_sample, disk)
    monitor.stop_reason = lambda sample, now: resource_stop(sample) or original_stop(sample, now)
    monitor.time = SimpleNamespace(sleep=lambda seconds: time.sleep(1))
    raise SystemExit(monitor.main())
