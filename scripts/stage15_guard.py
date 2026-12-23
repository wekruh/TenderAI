"""Stage 15 guarded inference using the Stage 12 Windows job monitor."""
import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import monitor_gpu_job as monitor
from scripts.stage10_run import resource_sample, resource_stop


def stop_reason(sample, now):
    if now is not None and now >= monitor.DEADLINE:
        return "deadline"
    if sample["available_bytes"] <= 3 * 1024**3:
        return "physical RAM reserve"
    return resource_stop(sample)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--base", type=Path, required=True)
    args = parser.parse_args()
    monitor.DEADLINE = datetime.now(timezone.utc) + timedelta(minutes=60)
    original = monitor.telemetry

    def sample(disk):
        data = resource_sample(original, disk)
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        values = [int(v.strip()) for v in result.stdout.splitlines()]
        if len(values) != len(data["gpus"]) or any(v < 0 or v > 100 for v in values):
            raise RuntimeError("GPU utilization telemetry unavailable")
        for gpu, value in zip(data["gpus"], values):
            gpu["utilization_percent"] = value
        return data

    monitor.telemetry = sample
    monitor.stop_reason = stop_reason
    monitor.time = SimpleNamespace(sleep=lambda _: time.sleep(1))
    initial = sample(args.work)
    reason = monitor.stop_reason(initial, datetime.now(timezone.utc))
    print(json.dumps({"preflight": initial, "stop": reason}), flush=True)
    if reason or initial["available_bytes"] < 5 * 1024**3:
        raise RuntimeError(reason or "At least 5 GiB available RAM required")
    import os
    os.environ.update(TENDERAI_STAGE12_MONITORED="1", HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
                      ANONYMIZED_TELEMETRY="False", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false")
    sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(args.work / "monitor.jsonl"),
                "--disk", str(args.work), "--", sys.executable,
                str(Path(__file__).with_name("stage12_run.py")), "infer",
                "--work", str(args.work), "--base", str(args.base)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
