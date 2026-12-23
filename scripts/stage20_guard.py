"""Stage 15 resource supervision for the independent Stage 20 run.

Inference requires an explicit authorization flag and a frozen question digest.
No model is loaded by preflight.
"""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import monitor_gpu_job as monitor
from scripts.stage10_run import resource_sample, resource_stop
from scripts.stage15_guard import stop_reason


def configure_monitor():
    monitor.DEADLINE = datetime.now(timezone.utc) + timedelta(minutes=60)
    original = monitor.telemetry
    def sample(disk):
        data = resource_sample(original, disk)
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        values = [int(x.strip()) for x in result.stdout.splitlines()]
        if len(values) != len(data["gpus"]) or any(not 0 <= x <= 100 for x in values):
            raise RuntimeError("GPU utilization unavailable")
        for gpu, value in zip(data["gpus"], values):
            gpu["utilization_percent"] = value
        return data
    monitor.telemetry = sample
    monitor.stop_reason = stop_reason
    monitor.time = SimpleNamespace(sleep=lambda _: time.sleep(1))


def validate_authorization(mode, work, digest, authorized):
    if mode in ("infer", "minilm") and not authorized:
        raise ValueError("Inference authorization required")
    if mode != "preflight":
        actual = hashlib.sha256((work / "questions.json").read_bytes()).hexdigest()
        if not digest or digest != actual:
            raise ValueError("Frozen question digest mismatch")


def intent_input(work):
    """Expose only IDs and questions to the local MiniLM router."""
    questions = json.loads((work / "questions.json").read_text(encoding="utf-8-sig"))
    if not questions or len({q["id"] for q in questions}) != len(questions):
        raise ValueError("Missing or duplicate question IDs")
    path = work / "intent-input.jsonl"
    with path.open("x", encoding="utf8") as stream:
        for row in questions:
            stream.write(json.dumps({k: row[k] for k in ("id", "question")},
                                    ensure_ascii=False) + "\n")
    return path


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["preflight", "prepare", "infer", "minilm"])
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--base", type=Path)
    p.add_argument("--minilm", type=Path)
    p.add_argument("--question-sha256")
    p.add_argument("--authorize-inference", action="store_true")
    a = p.parse_args()
    work = a.work.resolve(strict=True)
    if work.is_relative_to(ROOT):
        raise ValueError("Private work must be outside repository")
    validate_authorization(a.mode, work, a.question_sha256, a.authorize_inference)
    os.environ.update(TENDERAI_STAGE12_MONITORED="1", HF_HUB_OFFLINE="1",
                      TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
                      ANONYMIZED_TELEMETRY="False", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                      TOKENIZERS_PARALLELISM="false")
    configure_monitor()
    initial = monitor.telemetry(work)
    reason = stop_reason(initial, datetime.now(timezone.utc))
    print(json.dumps({"preflight": initial, "stop": reason}), flush=True)
    if reason or initial["available_bytes"] < 5 * 1024**3:
        raise RuntimeError(reason or "At least 5 GiB available RAM required")
    if a.mode == "preflight":
        return 0
    if a.mode == "minilm":
        if not a.minilm or not (a.minilm / "model.safetensors").is_file():
            raise ValueError("Verified local MiniLM required")
        intent_input(work)
        command = [sys.executable, "-m", "app.stage19_minilm", "--model", str(a.minilm),
                   "--input", str(work / "intent-input.jsonl"),
                   "--output", str(work / "intents.jsonl")]
    else:
        if not a.base:
            raise ValueError("Verified local base required")
        command = [sys.executable, str(ROOT / "scripts/stage12_run.py"), a.mode,
                   "--work", str(work), "--base", str(a.base)]
    old = sys.argv
    try:
        sys.argv = ["monitor", "--duration-minutes", "60", "--log",
                    str(work / ("monitor-" + a.mode + ".jsonl")), "--disk", str(work),
                    "--", *command]
        return monitor.main()
    finally:
        sys.argv = old


if __name__ == "__main__":
    raise SystemExit(main())
