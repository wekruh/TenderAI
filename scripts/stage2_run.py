"""Run paired Stage 2 variants on recorded retrieval, without oracle evidence."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def make_hits(db, retrieved, procedure):
    hits = []
    for item in retrieved:
        row = db.execute("select text from pages where document_id=? and page=?",
                         (item["document_id"], item["page"])).fetchone()
        if not row:
            raise ValueError("Missing retrieved page")
        hits.append(dict(item, text=row[0], context=row[0], procedure_id=procedure))
    return hits


def run(work, base):
    if os.environ.get("TENDERAI_STAGE2_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    local = Path(os.environ["LOCALAPPDATA"])
    questions = read_json(local / "TenderAI-v10-holdout/questions.json")
    cached = {r["id"]: r for r in read_lines(local / "TenderAI-v10-evaluation/results/holdout.jsonl")}
    if len(questions) != 30 or len({q["id"] for q in questions}) != 30:
        raise ValueError("Expected 30 unique development questions")
    dbpath = local / "TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite"
    db = sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True)
    from app.grounded_qa import combined_base
    from app.stage2_variants import generate_variant
    from core.models.local_model import NF4LocalModel
    from finetune.qa_v10_evaluation import source_names
    model = NF4LocalModel(combined_base(base), adapter=None, device="cuda").load()
    try:
        with (work / "results.jsonl").open("x", encoding="utf8", buffering=1) as out:
            for q in questions:
                record = cached[q["id"]]
                hits = make_hits(db, record["retrieved"], q["procedure"])
                if any(h["document_id"] != q["sha256"] for h in hits):
                    raise ValueError("Unexpected document in retrieval")
                result = {"id": q["id"], "baseline": record["C_plus"], "variants": {}}
                with source_names({q["sha256"]: q["document"]}):
                    for variant in ("context", "fallback", "simple"):
                        start = time.monotonic()
                        answer = generate_variant(model, q["question"], hits, variant, {q["sha256"]: q["document"]})
                        result["variants"][variant] = dict(answer=answer,
                            seconds=round(time.monotonic()-start, 3))
                out.write(json.dumps(result, ensure_ascii=False) + "\n")
                print(q["id"], flush=True)
    finally:
        db.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["launch", "worker"])
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--base", type=Path, required=True)
    a = p.parse_args()
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_DATASETS_OFFLINE="1", OMP_NUM_THREADS="1",
                      MKL_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false")
    if a.mode == "worker":
        run(a.work, a.base)
        return 0
    from scripts import monitor_gpu_job as monitor
    original = monitor.stop_reason
    def strict(sample, now):
        if sample["ram_percent"] >= 90:
            return "system RAM"
        return original(sample, now)
    monitor.stop_reason = strict
    os.environ["TENDERAI_STAGE2_MONITORED"] = "1"
    sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(a.work / "monitor.jsonl"),
                "--disk", str(a.work), "--", sys.executable, str(Path(__file__).resolve()),
                "worker", "--work", str(a.work), "--base", str(a.base)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())


