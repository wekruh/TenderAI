"""Launch the isolated Windows V5 demo using only existing local assets."""
import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import monitor_gpu_job as monitor
from scripts.stage10_run import resource_sample, resource_stop

REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"


def demo_resource_stop(sample):
    """Use the demo RAM reserve while retaining the other resource limits."""
    return resource_stop(sample, ram_percent_limit=None, min_available_gib=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, type=Path)
    for name in ("base", "adapter", "embedding"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--backup", action="store_true", help="Read-only lexical search without GPU")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()
    state = args.state.resolve()
    if not (state / "data/processed/tenderai.sqlite").is_file():
        parser.error("Local demo database is missing")
    if not 1024 <= args.port <= 65535:
        parser.error("Invalid local port")
    if args.backup:
        import psutil
        import shutil
        import time
        if psutil.virtual_memory().percent >= 85 or shutil.disk_usage(state).free <= 30 * 1024**3:
            parser.error("Insufficient RAM or disk headroom")
        env = dict(os.environ, TENDERAI_DEMO_STATE=str(state), HF_HUB_OFFLINE="1")
        script = Path(__file__).resolve().with_name("offline_search_backup.py")
        child = subprocess.Popen([sys.executable, "-m", "streamlit", "run", str(script),
                                  "--server.address=127.0.0.1", f"--server.port={args.port}",
                                  "--server.headless=true", "--browser.gatherUsageStats=false"], env=env)
        try:
            while child.poll() is None:
                if psutil.virtual_memory().percent > 90 or shutil.disk_usage(state).free <= 30 * 1024**3:
                    raise RuntimeError("Resource limit reached")
                time.sleep(5)
            return child.returncode
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait()
    if not all((args.base, args.adapter, args.embedding)):
        parser.error("--base, --adapter and --embedding are required for the full demo")
    base, adapter, embedding = (p.resolve() for p in (args.base, args.adapter, args.embedding))
    required = [
        state / "data/processed/tenderai.sqlite",
        state / "data/processed/chroma/chroma.sqlite3",
        base / "config.json",
        adapter / "adapter_config.json",
        adapter / "adapter_model.safetensors",
        embedding / "config.json",
    ]
    if base.name != REVISION or any(not p.is_file() for p in required):
        parser.error("Pinned base or required local demo assets are missing")
    if not (base / "model.safetensors.index.json").is_file():
        parser.error("The verified sharded model index is missing")
    # The monitor checks resources before launch and throughout the owned job.
    monitor.DEADLINE = datetime.now(timezone.utc) + timedelta(hours=4)
    sample = resource_sample(monitor.telemetry, state)
    reason = demo_resource_stop(sample)
    if reason:
        parser.error("Insufficient resource headroom for demo: " + str(reason))
    env = dict(os.environ, TENDERAI_DEMO_STATE=str(state),
               TENDERAI_BASE_MODEL=str(base), TENDERAI_ADAPTER=str(adapter),
               TENDERAI_EMBED_PATH=str(embedding), HF_HUB_OFFLINE="1",
               TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               PYTHONUTF8="1")
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="tenderai-demo-monitor-") as tmp:
        # A separate process receives the offline environment and owns the job.
        command = [sys.executable, "-c",
                   "import sys; sys.path.insert(0, sys.argv[1]); "
                   "import monitor_gpu_job as m; from datetime import datetime,timedelta,timezone; "
                   "from types import SimpleNamespace; import time; "
                   "from scripts.stage10_run import resource_sample; from scripts.launch_offline_demo import demo_resource_stop; "
                   "original=m.telemetry; m.telemetry=lambda disk:resource_sample(original,disk); "
                   "m.time=SimpleNamespace(sleep=lambda _:time.sleep(1)); "
                   "m.DEADLINE=datetime.now(timezone.utc)+timedelta(hours=4); "
                   "m.stop_reason=lambda sample,now:('deadline' if now>=m.DEADLINE else demo_resource_stop(sample)); "
                   "sys.exit(m.main())", str(root / "scripts"),
                   "--log", str(Path(tmp) / "telemetry.jsonl"), "--disk", str(state), "--",
                   sys.executable, "-m", "streamlit", "run",
                   str(root / "scripts/offline_demo_app.py"),
                   "--server.address=127.0.0.1", f"--server.port={args.port}",
                   "--server.headless=true",
                   "--browser.gatherUsageStats=false"]
        # Preserve monitor argument parsing after the import path.
        command[2] = command[2].replace("sys.exit(m.main())", "sys.argv.pop(1); sys.exit(m.main())")
        return subprocess.call(command, env=env, cwd=root)


if __name__ == "__main__":
    raise SystemExit(main())
