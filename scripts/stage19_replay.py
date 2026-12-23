"""Private CPU-only Stage 19 index and paired replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def private_path(path):
    p = Path(path).resolve()
    if p.is_relative_to(ROOT):
        raise ValueError("Private files must be outside the repository")
    return p


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def build_sources(provenance, pdf_dir, index_dir):
    from app.stage19_index import build_index
    index_dir = private_path(index_dir)
    index_dir.mkdir(exist_ok=False, parents=True)
    manifest = {}
    for entry in provenance:
        doc = entry["document"]
        path = (Path(pdf_dir) / doc).resolve()
        if path.parent != Path(pdf_dir).resolve() or path.suffix.lower() != ".pdf":
            raise ValueError("Invalid PDF path")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != entry["sha256"] or doc in manifest:
            raise ValueError("PDF hash or document identity mismatch")
        index = index_dir / (digest + ".jsonl")
        build_index(path, index, document_id=digest, procedure_id=entry["procedure"],
                    lot_id=None, version="source")
        manifest[doc] = {"path": str(index), "scope": {
            "document_id": digest, "procedure_id": entry["procedure"],
            "lot_id": None, "version": "source"}}
    (index_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    return manifest


def compare(question, index, scope, cached, intent, answer, model_enabled):
    rules = answer(question, index, scope)
    semantic = (answer(question, index, scope, intent=intent) if model_enabled and intent is not None
                else {"status": "abstain", "answer": "", "sources": [],
                      "guard_reason": "unknown_intent" if model_enabled else "model_unavailable"})
    fallback = answer(question, index, scope, cached=cached)
    semantic_fallback = (answer(question, index, scope, cached=cached, intent=intent)
                         if model_enabled and intent is not None else semantic)
    return {"index_rules": rules, "minilm": semantic, "index_fallback": fallback,
            "minilm_fallback": semantic_fallback}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["build", "replay", "model"])
    p.add_argument("--provenance", type=Path)
    p.add_argument("--pdf-dir", type=Path)
    p.add_argument("--index-dir", type=Path)
    p.add_argument("--questions", type=Path)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--intents", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--model", type=Path)
    args = p.parse_args()
    output = private_path(args.output)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_DATASETS_OFFLINE="1", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
                      TOKENIZERS_PARALLELISM="false")
    if args.mode == "build":
        build_sources(load_json(args.provenance), args.pdf_dir, args.index_dir)
        return
    if args.mode == "model":
        guarded_model(args.model, args.questions, output)
        return
    from app.stage19_answer import answer
    from scripts.stage16_replay import read_rows
    manifest = load_json(args.index_dir / "manifest.json")
    questions = load_json(args.questions)
    baseline = read_rows(args.baseline) if args.baseline else {}
    intents = read_rows(args.intents) if args.intents else {}
    ids = {q["id"] for q in questions}
    if len(ids) != len(questions) or (baseline and set(baseline) != ids) or (intents and set(intents) != ids):
        raise ValueError("ID sets differ")
    out = []
    for q in questions:
        key = q["id"]
        source = manifest[q["document"]]
        if Path(source["path"]).resolve().parent != args.index_dir.resolve():
            raise ValueError("Index path escapes its directory")
        if source["scope"]["procedure_id"] != q["procedure"]:
            raise ValueError("Procedure mismatch")
        prior = baseline.get(key, {})
        if prior and prior["question"] != q["question"]:
            raise ValueError("Question mismatch")
        intent = intents.get(key, {})
        if intent and intent["question"] != q["question"]:
            raise ValueError("Intent question mismatch")
        cached = prior.get("output")
        out.append(dict(id=key, question=q["question"], stage17=prior.get("output", prior.get("retry")),
                        **compare(q["question"], source["path"], source["scope"], cached,
                                  intent.get("intent"), answer, bool(args.intents))))
    with output.open("x", encoding="utf8") as stream:
        for row in out:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Replayed {len(out)} records")


def guarded_model(model, questions, output):
    import subprocess
    import time
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    from scripts import monitor_gpu_job as monitor
    from scripts.stage10_run import resource_sample, resource_stop
    if not model or not (model / "model.safetensors").is_file():
        raise ValueError("A local safetensors model is required")
    original = monitor.telemetry
    monitor.DEADLINE = datetime.now(timezone.utc) + timedelta(minutes=10)
    def sample(disk):
        import psutil
        data = resource_sample(original, disk)
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu",
                              "--format=csv,noheader,nounits"], capture_output=True,
                             text=True, timeout=5, check=True,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        values = [int(v.strip()) for v in gpu.stdout.splitlines()]
        if len(values) != len(data["gpus"]) or any(v < 0 or v > 100 for v in values):
            raise RuntimeError("GPU utilization telemetry unavailable")
        for g, value in zip(data["gpus"], values):
            g["utilization_percent"] = value
        proc = psutil.Process()
        data["owned_tree_rss_bytes"] = sum(p.memory_info().rss for p in [proc, *proc.children(recursive=True)]
                                           if p.is_running())
        return data
    monitor.telemetry = sample
    def stop(s, now):
        return ("deadline" if now >= monitor.DEADLINE else None) or resource_stop(s)
    monitor.stop_reason = stop
    monitor.time = SimpleNamespace(sleep=lambda _: time.sleep(1))
    initial = sample(output.parent)
    reason = stop(initial, datetime.now(timezone.utc))
    print(json.dumps({"preflight": initial, "stop": reason}), flush=True)
    if reason or initial["available_bytes"] < 5 * 1024**3:
        raise RuntimeError(reason or "At least 5 GiB available RAM required")
    old = sys.argv
    try:
        sys.argv = ["monitor", "--duration-minutes", "10", "--log",
                    str(output.with_suffix(".monitor.jsonl")), "--disk", str(output.parent),
                    "--", sys.executable, "-m", "app.stage19_minilm", "--model", str(model),
                    "--input", str(questions), "--output", str(output)]
        code = monitor.main()
        if code:
            raise RuntimeError(f"Monitored model job exited {code}")
    finally:
        sys.argv = old


if __name__ == "__main__":
    main()
