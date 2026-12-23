"""Paired Stage 4 evaluation using recorded real retrieval, without oracle inputs."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.stage2_run import make_hits, read_json, read_lines


def run(work, base):
    if os.environ.get("TENDERAI_STAGE4_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    local = Path(os.environ["LOCALAPPDATA"])
    questions = read_json(local / "TenderAI-v10-holdout/questions.json")
    cached = {r["id"]: r for r in read_lines(local / "TenderAI-v10-evaluation/results/holdout.jsonl")}
    if len(questions) != 30 or len({q["id"] for q in questions}) != 30:
        raise ValueError("Expected 30 unique development questions")
    dbpath = local / "TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite"
    db = sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True)
    from app.grounded_qa import combined_base
    from app.stage4_qa import generate_stage4, select_answer, source_blocks, question_fields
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
                names = {q["sha256"]: q["document"]}
                with source_names(names):
                    for variant in ("B", "C"):
                        start = time.monotonic()
                        answer = generate_stage4(model, q["question"], hits, variant,
                                                 baseline=record["C_plus"], names=names)
                        result["variants"][variant] = dict(answer=answer, seconds=round(time.monotonic()-start, 3))
                    start = time.monotonic()
                    combined = select_answer(q["question"], record["C_plus"], result["variants"]["C"]["answer"],
                                             source_blocks(hits, names, contextual=True, question=q["question"]),
                                             question_fields(q["question"]))
                    result["variants"]["D"] = dict(answer=combined, seconds=round(time.monotonic()-start, 3))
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
        return "system RAM" if sample["ram_percent"] >= 90 else original(sample, now)
    monitor.stop_reason = strict
    os.environ["TENDERAI_STAGE4_MONITORED"] = "1"
    sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(a.work / "monitor.jsonl"),
                "--disk", str(a.work), "--", sys.executable, str(Path(__file__).resolve()),
                "worker", "--work", str(a.work), "--base", str(a.base)]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
