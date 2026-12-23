"""Sequential, monitored PDF extraction comparison."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def worker(work, mode, manifest):
    if os.environ.get("TENDERAI_STAGE11_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    if mode == "install":
        subprocess.run(["uv", "pip", "install", "--no-cache", "--python", sys.executable,
                        "--target", str(work / "deps"), "pdfplumber"], check=True)
        return
    sys.path.insert(0, str(work / "deps"))
    entries = json.loads(manifest.read_text(encoding="utf-8-sig"))
    outpath = work / (mode + ".jsonl")
    with outpath.open("x", encoding="utf8") as out:
        for entry in entries:
            path = Path(entry["path"])
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            start = time.monotonic()
            if mode == "current":
                from core.ingestion.pipeline import pages
                from app.stage9_tables import extract_tables
                texts = pages(path)
                tables = extract_tables(path, digest)
                records = [{"page": i, "text": t, "rows": [r for r in tables if r["page"] == i]}
                           for i, t in enumerate(texts, 1)]
            else:
                import pdfplumber
                with pdfplumber.open(path) as pdf:
                    records = []
                    for i, page in enumerate(pdf.pages, 1):
                        tables = [{"bbox": list(t.bbox), "cells": t.extract()}
                                  for t in page.find_tables()]
                        records.append({"page": i, "text": page.extract_text() or "", "rows": tables})
                        page.close()
            out.write(json.dumps({"document_id": digest, "name": path.name,
                                  "pages": records, "seconds": time.monotonic()-start},
                                 ensure_ascii=False) + "\n")
            out.flush()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("launch_mode", choices=["launch", "worker"])
    p.add_argument("--mode", choices=["install", "current", "plumber"], required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    a = p.parse_args()
    os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    if a.launch_mode == "worker":
        return worker(a.work, a.mode, a.manifest)
    from scripts import monitor_gpu_job as monitor
    from scripts.stage10_run import resource_sample, resource_stop
    from types import SimpleNamespace
    monitor.time = SimpleNamespace(sleep=lambda seconds: time.sleep(1))
    original_telemetry, original_stop = monitor.telemetry, monitor.stop_reason
    monitor.telemetry = lambda disk: resource_sample(original_telemetry, disk)
    monitor.stop_reason = lambda sample, now: resource_stop(sample) or original_stop(sample, now)
    os.environ["TENDERAI_STAGE11_MONITORED"] = "1"
    sys.argv = ["monitor", "--duration-minutes", "30", "--log",
                str(a.work / (a.mode + "-" + str(time.time_ns()) + "-monitor.jsonl")), "--disk", str(a.work), "--",
                sys.executable, str(Path(__file__).resolve()), "worker", "--mode", a.mode,
                "--work", str(a.work), "--manifest", str(a.manifest)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
