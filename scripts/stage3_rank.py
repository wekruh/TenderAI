"""CPU cross-encoder comparison on frozen retrieved pages. No oracle candidates."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import time


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def metrics(ranks):
    if not ranks:
        raise ValueError("Empty evaluation")
    return {**{f"hit@{k}": sum(0 < r <= k for r in ranks) / len(ranks)
               for k in (1, 3, 5)},
            "mrr": sum(1 / r if r else 0 for r in ranks) / len(ranks)}


def rank_of(rows, predicate):
    return next((i for i, row in enumerate(rows, 1) if predicate(row)), 0)


def run(local, model_path, output):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    if not model_path.is_dir():
        raise FileNotFoundError(model_path)
    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    questions = read(local / "TenderAI-v10-holdout/questions.json")
    refs = {r["id"]: r for r in read(local / "TenderAI-stage1/references-verified.json")}
    records = {r["id"]: r for r in map(json.loads, (local / "TenderAI-v10-evaluation/results/holdout.jsonl").read_text(encoding="utf8").splitlines())}
    if len(questions) != 30 or len({q["id"] for q in questions}) != 30:
        raise ValueError("Expected 30 unique questions")
    path = local / "TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite"
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    from sentence_transformers import CrossEncoder
    model = CrossEncoder(str(model_path), device="cpu", max_length=256)
    results = []
    try:
        for q in questions:
            ref = refs[q["id"]]
            rows = []
            for hit in records[q["id"]]["retrieved"]:
                row = db.execute("select text from pages where document_id=? and page=?",
                                 (hit["document_id"], hit["page"])).fetchone()
                if not row:
                    raise ValueError("Missing page")
                rows.append(dict(hit, text=row[0]))
            start = time.monotonic()
            scores = model.predict([(q["question"], r["text"]) for r in rows], batch_size=4) if rows else []
            if len(scores) != len(rows) or not all(math.isfinite(float(s)) for s in scores):
                raise ValueError("Invalid scores")
            seconds = time.monotonic() - start
            ranked = [rows[i] for i in sorted(range(len(rows)), key=lambda i: -float(scores[i]))]
            page = lambda r: r["document_id"] == ref["sha256"] and r["page"] == ref["page"]
            quote = lambda r: page(r) and normalize(ref["quote"]) in normalize(r["text"])
            results.append({"id": q["id"], "seconds": seconds,
                            "before_page": rank_of(rows, page), "after_page": rank_of(ranked, page),
                            "before_quote": rank_of(rows, quote), "after_quote": rank_of(ranked, quote)})
    finally:
        db.close()
    summary = {key: metrics([r[key] for r in results]) for key in
               ("before_page", "after_page", "before_quote", "after_quote")}
    output.write_text(json.dumps({"summary": summary, "results": results}, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    run(Path(os.environ["LOCALAPPDATA"]), args.model, args.output)
