"""Paired hybrid evaluation with isolated retrieval and monitored local inference."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time


def resource_sample(original, disk):
    """Add physical and Windows system commit headroom to monitor telemetry."""
    import ctypes
    from ctypes import wintypes
    import psutil
    class PerformanceInfo(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD)] + [(name, ctypes.c_size_t) for name in
                    ('CommitTotal', 'CommitLimit', 'CommitPeak', 'PhysicalTotal',
                     'PhysicalAvailable', 'SystemCache', 'KernelTotal', 'KernelPaged',
                     'KernelNonpaged', 'PageSize')] + [(name, wintypes.DWORD) for name in
                    ('HandleCount', 'ProcessCount', 'ThreadCount')]
    info = PerformanceInfo()
    info.cb = ctypes.sizeof(info)
    api = ctypes.WinDLL('psapi', use_last_error=True).GetPerformanceInfo
    api.argtypes = [ctypes.POINTER(PerformanceInfo), wintypes.DWORD]
    if not api(ctypes.byref(info), info.cb) or not info.CommitLimit or not info.PageSize:
        raise RuntimeError('Commit telemetry unavailable')
    sample = original(disk)
    sample.update(available_bytes=psutil.virtual_memory().available,
                  commit_percent=100 * info.CommitTotal / info.CommitLimit)
    return sample


def resource_stop(sample, *, ram_percent_limit=80, min_available_gib=3):
    gib = 1024 ** 3
    if ((ram_percent_limit is not None and sample['ram_percent'] >= ram_percent_limit)
            or sample['available_bytes'] < min_available_gib * gib):
        return 'physical RAM reserve'
    if sample['commit_percent'] >= 80:
        return 'commit reserve'
    if any(g['temperature_c'] >= 80 for g in sample['gpus']):
        return 'GPU temperature'
    if sample['disk_free_bytes'] < 35 * gib:
        return 'disk reserve'
    return None

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def validate(rows, work):
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Missing or duplicate questions")
    for r in rows:
        name = r["document"]
        if Path(name).name != name or not name.lower().endswith(".pdf"):
            raise ValueError("Invalid document path")
        if not (work / name).is_file() or not r.get("procedure") or not r.get("question"):
            raise ValueError("Missing input")


def worker(work, base):
    if os.environ.get("TENDERAI_STAGE10_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    local = Path(os.environ["LOCALAPPDATA"])
    sys.path.append(str(local / "TenderAI-app-check311/Lib/site-packages"))
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer
    from database.store import initialize
    from core.ingestion.pipeline import ingest
    from core.retrieval.search import Search
    from core.models.local_model import NF4LocalModel
    from app.grounded_qa import combined_base, generate_combined_answer
    from app.stage4_qa import source_blocks, question_fields
    from app.stage9_tables import extract_tables
    from app.stage10_hybrid import route_question, combine_answer
    from scripts.stage5_run import COMMON, FORMATS
    from scripts.stage6_replay import parse_variant
    from finetune.qa_v10_evaluation import source_names

    rows = json.loads((work / "questions.json").read_text(encoding="utf-8-sig"))
    validate(rows, work)
    index = work / "index"
    if index.exists() or (work / "results.jsonl").exists():
        raise FileExistsError("Use a fresh run directory")
    index.mkdir()
    db = initialize(index / "tenderai.sqlite")
    search = Search.__new__(Search)
    search.db = db
    embed = local / "TenderAI-retrieval-models/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
    search.embed = SentenceTransformer(str(embed), device="cpu")
    search.client = chromadb.PersistentClient(path=str(index / "chroma"), settings=Settings(anonymized_telemetry=False))
    search.col = search.client.get_or_create_collection("tender_chunks", metadata={"hnsw:space": "cosine"}, embedding_function=None)
    try:
        docs = sorted({(r["procedure"], r["document"]) for r in rows})
        names = {}
        tables = {}
        scopes = {}
        for procedure, name in docs:
            digest = hashlib.sha256((work / name).read_bytes()).hexdigest()
            names[digest] = name
            scopes[(procedure, name)] = digest
            db.execute("INSERT OR IGNORE INTO procedures(id) VALUES (?)", (procedure,))
            ingest(db, work / name, "local:" + name, procedure_id=procedure, version="source")
            tables[(procedure, name)] = extract_tables(work / name, digest, procedure_id=procedure, version="source")
        search.index("fixed")
        model = NF4LocalModel(combined_base(base), adapter=None, device="cuda").load()
        with (work / "results.jsonl").open("x", encoding="utf8", buffering=1) as out:
            for row in rows:
                start = time.monotonic()
                key = (row["procedure"], row["document"])
                digest = scopes[key]
                hits = search.search(row["question"], k=5, strategy="fixed", hybrid=True,
                                     parent=True, focus=True, rerank=False, procedure_ids=[row["procedure"]])
                with source_names(names):
                    baseline = generate_combined_answer(model, row["question"], hits)
                scope = dict(document_id=digest, procedure_id=row["procedure"], version="source")
                route = route_question(row["question"], tables[key], **scope)
                answer, requested, raw, evidence = None, None, "", []
                if route["route"] == "text" and route.get("reason") not in {"missing_field", "ambiguous_row", "uncertain_extraction"}:
                    blocks = source_blocks(hits, names, contextual=True, question=row["question"])
                    evidence = [dict(b, id=f"E{i}") for i, b in enumerate(blocks, 1)]
                    payload = {"question": row["question"], "requested_fields": question_fields(row["question"]),
                               "evidence": [dict(b, evidence_id=b["id"]) for b in evidence]}
                    raw = model.chat([{"role": "system", "content": COMMON + FORMATS["B"]},
                                      {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                                     adapter=False, max_new_tokens=420) if evidence else ""
                    answer, requested = parse_variant(raw, "B")
                hybrid = combine_answer(row["question"], tables[key], ai_answer=answer, evidence=evidence,
                                        requested_id=requested, **scope)
                out.write(json.dumps({"id": row["id"], "question": row["question"], "baseline": baseline,
                                      "hybrid": hybrid, "route": route, "raw": raw, "evidence": evidence,
                                      "seconds": round(time.monotonic()-start, 3)}, ensure_ascii=False) + "\n")
                print(row["id"], flush=True)
    finally:
        db.close()
        search.client._system.stop()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["launch", "worker"])
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
                      ANONYMIZED_TELEMETRY="False", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      TOKENIZERS_PARALLELISM="false")
    if a.mode == "worker":
        return worker(a.work, a.base)
    from scripts import monitor_gpu_job as monitor
    from types import SimpleNamespace
    monitor.time = SimpleNamespace(sleep=lambda seconds: time.sleep(1))
    original_telemetry = monitor.telemetry
    original_stop = monitor.stop_reason
    monitor.telemetry = lambda disk: resource_sample(original_telemetry, disk)
    monitor.stop_reason = lambda s, now: resource_stop(s) or original_stop(s, now)
    os.environ["TENDERAI_STAGE10_MONITORED"] = "1"
    sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(a.work / "monitor.jsonl"),
                "--disk", str(a.work), "--", sys.executable, str(Path(__file__).resolve()),
                "worker", "--work", str(a.work), "--base", str(a.base)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
