"""Stage 1 paired evidence interventions on frozen development questions."""
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def strict_stop(sample, now, original):
    if sample["ram_percent"] >= 90:
        return "system RAM"
    return original(sample, now)


def run(work, base):
    if os.environ.get("TENDERAI_STAGE1_MONITORED") != "1":
        raise RuntimeError("Monitored launch required")
    local = Path(os.environ["LOCALAPPDATA"])
    questions = read(local / "TenderAI-v10-holdout/questions.json")
    refs = read(work / "references-verified.json")
    refs = {r["id"]: r for r in refs}
    rows = [json.loads(line) for line in
            (local / "TenderAI-v10-evaluation/results/holdout.jsonl").read_text(encoding="utf8").splitlines()]
    cached = {r["id"]: r for r in rows}
    if len(questions) != 30 or set(refs) != {q["id"] for q in questions}:
        raise ValueError("Reference ID mismatch")
    dbpath = local / "TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite"
    db = sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True)
    from app.grounded_qa import combined_base, generate_combined_answer
    from core.models.local_model import NF4LocalModel
    model = NF4LocalModel(combined_base(base), adapter=None, device="cuda").load()
    try:
        with (work / "results.jsonl").open("x", encoding="utf8", buffering=1) as out:
            for q in questions:
                r = refs[q["id"]]
                if r["sha256"] != q["sha256"]:
                    raise ValueError("Source mismatch")
                row = db.execute("select text from pages where document_id=? and page=?",
                                 (q["sha256"], r["page"])).fetchone()
                if not row:
                    raise ValueError("Missing reference page")
                hit = dict(document_id=q["sha256"], page=r["page"], text=row[0],
                           context=row[0], procedure_id=q["procedure"])
                quote = r["quote"]
                import re
                norm = lambda s: re.sub(r"\s+", " ", s).strip()
                if norm(quote) not in norm(row[0]):
                    raise ValueError("Reference quote absent from page")
                # Explicit document names for citation formatting.
                from finetune.qa_v10_evaluation import source_names
                result = {"id": q["id"], "A": cached[q["id"]]["C_plus"],
                          "A_origin": "cached_live_c_plus", "page": r["page"]}
                with source_names({q["sha256"]: q["document"]}):
                    for label, evidence in (("B", hit), ("C", dict(hit, text=quote, context=quote))):
                        start = time.monotonic()
                        answer = generate_combined_answer(model, q["question"], [evidence])
                        result[label] = {k: answer.get(k) for k in
                            ("answer", "insufficient", "unsupported", "uncertainty",
                             "answer_mode", "combination_mode", "source_excerpts")}
                        result[label]["seconds"] = round(time.monotonic()-start, 3)
                out.write(json.dumps(result, ensure_ascii=False) + "\n")
                print(q["id"], flush=True)
    finally:
        db.close()


if __name__ == "__main__":
    import argparse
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
    else:
        from scripts import monitor_gpu_job as monitor
        original = monitor.stop_reason
        monitor.stop_reason = lambda sample, now: strict_stop(sample, now, original)
        os.environ["TENDERAI_STAGE1_MONITORED"] = "1"
        sys.argv = ["monitor", "--duration-minutes", "60", "--log", str(a.work / "monitor.jsonl"),
                    "--disk", str(a.work), "--", sys.executable, str(Path(__file__).resolve()),
                    "worker", "--work", str(a.work), "--base", str(a.base)]
        raise SystemExit(monitor.main())
