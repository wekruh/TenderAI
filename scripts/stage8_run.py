"""Fresh-procedure retrieval and paired context binding experiment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def validate_questions(rows, directory):
    if not rows or len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Missing or duplicate question IDs")
    for row in rows:
        if not row.get("procedure") or not row.get("question"):
            raise ValueError("Missing procedure or question")
        name = row["document"]
        if Path(name).name != name or not name.lower().endswith(".pdf"):
            raise ValueError("Invalid PDF filename")
        if not (directory / name).is_file():
            raise FileNotFoundError(name)


def worker(work, base):
    if os.environ.get("TENDERAI_STAGE8_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    local = Path(os.environ["LOCALAPPDATA"])
    # Reuse installed CPU retrieval packages without modifying either environment.
    sys.path.append(str(local / "TenderAI-app-check311/Lib/site-packages"))
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer
    from database.store import initialize
    from core.ingestion.pipeline import ingest
    from core.retrieval.search import Search
    from app.grounded_qa import combined_base
    from core.models.local_model import NF4LocalModel
    from scripts.stage5_run import COMMON, FORMATS, payload_hash
    from app.stage6_verify import verify_answer
    from app.stage7_context import bind_context
    from app.stage8_layout import enrich_evidence
    from scripts.stage8_replay import screen_record
    from scripts.stage6_replay import parse_variant

    rows = json.loads((work / "questions.json").read_text(encoding="utf-8-sig"))
    validate_questions(rows, work)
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
        docs = {(r["procedure"], r["document"]) for r in rows}
        for procedure, name in sorted(docs):
            db.execute("INSERT OR IGNORE INTO procedures(id) VALUES (?)", (procedure,))
            ingest(db, work / name, "local:" + name, procedure_id=procedure, version="source")
        search.index("fixed")
        names = {hashlib.sha256((work / name).read_bytes()).hexdigest(): name for _, name in docs}
        from app.stage4_qa import source_blocks, question_fields
        payloads = []
        for row in rows:
            hits = search.search(row["question"], k=5, strategy="fixed", hybrid=True,
                                 parent=True, focus=True, rerank=False, procedure_ids=[row["procedure"]])
            blocks = source_blocks(hits, names, contextual=True, question=row["question"])
            evidence = [dict(b, id=f"E{i}") for i, b in enumerate(blocks, 1)]
            evidence = enrich_evidence(evidence, work / row["document"])
            payload = {"question": row["question"], "requested_fields": question_fields(row["question"]),
                       "evidence": [dict(b, evidence_id=b["id"]) for b in evidence]}
            payloads.append((row, evidence, payload))
        model = NF4LocalModel(combined_base(base), adapter=None, device="cuda").load()
        with (work / "results.jsonl").open("x", encoding="utf8", buffering=1) as out:
            for row, evidence, payload in payloads:
                start = time.monotonic()
                raw = model.chat([{"role": "system", "content": COMMON + FORMATS["B"]},
                                  {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
                                 adapter=False, max_new_tokens=420) if evidence else ""
                answer, requested = parse_variant(raw, "B")
                old = verify_answer(answer, evidence, requested_id=requested, question=row["question"])
                new = bind_context(answer, evidence, requested_id=requested, question=row["question"])
                record = {"id": row["id"], "question": row["question"], "evidence": evidence,
                          "payload_hash": payload_hash(payload), "raw": raw, "answer": answer,
                          "requested_id": requested, "stage6": old, "stage8": new,
                          "seconds": round(time.monotonic()-start, 3)}
                record["stage8_screened"] = screen_record(record)
                out.write(json.dumps(record, ensure_ascii=False) + "\n")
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
    original = monitor.stop_reason
    monitor.stop_reason = lambda s, now: "system RAM" if s["ram_percent"] >= 90 else original(s, now)
    os.environ["TENDERAI_STAGE8_MONITORED"] = "1"
    sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(a.work / "monitor.jsonl"),
                "--disk", str(a.work), "--", sys.executable, str(Path(__file__).resolve()),
                "worker", "--work", str(a.work), "--base", str(a.base)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
