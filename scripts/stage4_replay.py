"""Revalidate recorded Stage 4 outputs without model execution."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.stage2_run import make_hits, read_json, read_lines
from app.stage4_qa import source_blocks, question_fields, validate_answer, select_answer


def replay(work):
    local = Path(os.environ["LOCALAPPDATA"])
    questions = {q["id"]: q for q in read_json(local / "TenderAI-v10-holdout/questions.json")}
    cached = {r["id"]: r for r in read_lines(local / "TenderAI-v10-evaluation/results/holdout.jsonl")}
    dbpath = local / "TenderAI-v10-evaluation/holdout-state/data/processed/tenderai.sqlite"
    db = sqlite3.connect(dbpath.as_uri() + "?mode=ro", uri=True)
    try:
        rows = read_lines(work / "results.jsonl")
        if len(rows) != 30 or len({r["id"] for r in rows}) != 30:
            raise ValueError("Incomplete run")
        with (work / "replay.jsonl").open("x", encoding="utf8") as out:
            for row in rows:
                q = questions[row["id"]]
                hits = make_hits(db, cached[q["id"]]["retrieved"], q["procedure"])
                names = {q["sha256"]: q["document"]}
                variants = {}
                for variant in ("B", "C"):
                    blocks = source_blocks(hits, names, contextual=variant == "C", question=q["question"])
                    fields = question_fields(q["question"]) if variant == "C" else []
                    raw = row["variants"][variant]["answer"].get("raw", "")
                    variants[variant] = dict(answer=validate_answer(raw, blocks, q["question"], fields),
                                             seconds=row["variants"][variant]["seconds"])
                blocks = source_blocks(hits, names, contextual=True, question=q["question"])
                variants["D"] = dict(answer=select_answer(q["question"], row["baseline"],
                    variants["C"]["answer"], blocks, question_fields(q["question"])), seconds=0)
                out.write(json.dumps(dict(id=q["id"], baseline=row["baseline"], variants=variants),
                                     ensure_ascii=False) + "\n")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", required=True, type=Path)
    replay(parser.parse_args().work)
