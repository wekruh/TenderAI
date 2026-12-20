"""Compare application search with and without reranking on an isolated index copy."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.stage3_rank import metrics, normalize, rank_of


def run(local, embed_path, rank_path, output):
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      CUDA_VISIBLE_DEVICES="", ANONYMIZED_TELEMETRY="False",
                      OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer, CrossEncoder
    from core.retrieval.search import Search
    if not embed_path.is_dir() or not rank_path.is_dir():
        raise FileNotFoundError("Local model snapshot missing")
    def read(path):
        return json.loads(path.read_text(encoding="utf-8-sig"))
    qs = read(local / "TenderAI-v10-holdout/questions.json")
    refs = {r["id"]: r for r in read(local / "TenderAI-stage1/references-verified.json")}
    source = local / "TenderAI-v10-evaluation/holdout-state/data/processed"
    if len(qs) != 30 or len({q["id"] for q in qs}) != 30:
        raise ValueError("Expected 30 unique questions")
    with tempfile.TemporaryDirectory(prefix="TenderAI-rank-", dir=local) as tmp:
        index = Path(tmp) / "chroma"
        shutil.copytree(source / "chroma", index)
        search = Search.__new__(Search)
        search.db = sqlite3.connect((source / "tenderai.sqlite").as_uri() + "?mode=ro", uri=True)
        search.db.row_factory = sqlite3.Row
        search.client = chromadb.PersistentClient(path=str(index), settings=Settings(anonymized_telemetry=False))
        search.col = search.client.get_collection("tender_chunks", embedding_function=None)
        search.embed = SentenceTransformer(str(embed_path), device="cpu")
        search._cross = CrossEncoder(str(rank_path), device="cpu", max_length=256)
        results = []
        try:
            for q in qs:
                ref = refs[q["id"]]
                result = {"id": q["id"]}
                for name, rerank in (("before", False), ("after", True)):
                    start = time.monotonic()
                    hits = search.search(q["question"], k=5, strategy="fixed", hybrid=True,
                        parent=True, focus=True, rerank=rerank, procedure_ids=[q["procedure"]])
                    if hits.rerank_warning:
                        raise ValueError(hits.rerank_warning)
                    result[name + "_seconds"] = time.monotonic() - start
                    page = lambda h: h["document_id"] == ref["sha256"] and h["page"] == ref["page"]
                    quote = lambda h: page(h) and normalize(ref["quote"]) in normalize(h["text"])
                    result[name + "_page"] = rank_of(hits, page)
                    result[name + "_quote"] = rank_of(hits, quote)
                results.append(result)
        finally:
            search.db.close()
            search.client._system.stop()
    keys = ("before_page", "after_page", "before_quote", "after_quote")
    output.write_text(json.dumps({"summary": {k: metrics([r[k] for r in results]) for k in keys},
                                  "results": results}, indent=2), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--embed", type=Path, required=True)
    p.add_argument("--rank", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    run(Path(os.environ["LOCALAPPDATA"]), a.embed, a.rank, a.output)
