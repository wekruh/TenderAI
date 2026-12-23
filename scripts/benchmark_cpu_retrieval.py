"""Compare scoped retrieval methods on local source-backed development cases."""
import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.retrieval.experimental_ranker import ExperimentalRanker, word_chunks


def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def build_pages(manifest, root=ROOT):
    from pypdf import PdfReader
    pages = []
    for doc in manifest:
        path = root / doc["path"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != doc["sha256"]:
            raise ValueError(f"Source hash mismatch: {path.name}")
        for page, item in enumerate(PdfReader(path).pages, 1):
            text = " ".join((item.extract_text() or "").split())
            if text:
                pages.append({"document": path.stem, "page": page, "text": text})
    return pages


def chunk_pages(pages, size, overlap):
    return [{**page, "text": chunk} for page in pages
            for chunk in word_chunks(page["text"], size, overlap)]


def measure(hits, gold):
    pages = [(r["document"], r["page"]) for r in hits]
    ranks = [i for i, p in enumerate(pages, 1) if p in gold]
    return {"first_rank": min(ranks) if ranks else None,
            "recall": len(set(pages) & gold) / len(gold), "pages": pages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encoder", type=Path, required=True)
    parser.add_argument("--reranker", type=Path, required=True)
    parser.add_argument("--source-map", type=Path, required=True, help="Source provenance JSONL")
    parser.add_argument("--questions", action="store_true", help="Use natural QA questions instead of excerpt queries")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(ROOT):
        parser.error("Store raw evidence outside the repository")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = ""
    import torch
    torch.set_num_threads(4)
    from sentence_transformers import SentenceTransformer, CrossEncoder
    encoder = SentenceTransformer(str(args.encoder), device="cpu", local_files_only=True)
    reranker = CrossEncoder(str(args.reranker), device="cpu", max_length=256)
    manifest = json.loads((ROOT / "docs/SOURCE_DOCUMENTS.json").read_text(encoding="utf8"))
    pages = build_pages(manifest)
    paths = {Path(d["path"]).stem for d in manifest}
    queries = []
    for row in read_lines(ROOT / "data/finetune/test_real.jsonl"):
        meta = row["metadata"]
        queries.append({"id": meta["id"], "query": row["messages"][1]["content"].removeprefix("Excerpt:\n"),
                        "gold": [(meta["document"], meta["page"])], "procedures": [meta["procedure"]]})
    if args.questions:
        queries = [{"id": r["id"], "query": r["question"],
                    "gold": [(e["document"], e["page"]) for e in r["evidence"]],
                    "procedures": r["procedure_refs"]}
                   for r in read_lines(ROOT / "data/eval/eval_cases.jsonl")
                   if r.get("evidence") and r["category"] != "insufficient"]
    # Procedure membership comes from source provenance, never gold page IDs.
    procedures = {}
    for source in read_lines(args.source_map):
        if source.get("procedure"):
            procedures.setdefault(source["procedure"], set()).add(Path(source["local_path"]).stem)
    if any(not q["procedures"] or any(p not in procedures for p in q["procedures"]) for q in queries):
        raise ValueError("Unknown procedure scope")
    if any(p[0] not in paths for q in queries for p in q["gold"]):
        raise ValueError("Gold document missing from source inventory")
    results = {"note": "Natural questions" if args.questions else "Excerpt-to-page retrieval diagnostic",
               "scope": "Procedure scope supplied by development metadata. Gold pages used only for scoring.",
               "queries": len(queries), "variants": {}}
    for size, overlap in ((160, 30), (320, 60)):
        start = time.monotonic()
        chunks = chunk_pages(pages, size, overlap)
        rankers = {}
        for scope in sorted({tuple(q["procedures"]) for q in queries}):
            docs = set().union(*(procedures[p] for p in scope))
            rankers[scope] = ExperimentalRanker([r for r in chunks if r["document"] in docs], encoder, reranker)
        indexing = time.monotonic() - start
        for method in ("bm25", "semantic", "hybrid", "rerank"):
            cases = []
            for q in queries:
                t = time.monotonic()
                hits = rankers[tuple(q["procedures"])].rank(q["query"], method, 5)
                cases.append({"id": q["id"], **measure(hits, set(q["gold"])),
                              "seconds": time.monotonic() - t})
            n = len(cases)
            summary = {"hit1": sum(r["first_rank"] == 1 for r in cases) / n,
                       "hit5": sum(r["first_rank"] is not None for r in cases) / n,
                       "mrr5": sum(1 / r["first_rank"] if r["first_rank"] else 0 for r in cases) / n,
                       "recall5": sum(r["recall"] for r in cases) / n,
                       "seconds_per_query": sum(r["seconds"] for r in cases) / n,
                       "index_seconds": indexing, "cases": cases}
            results["variants"][f"{size}/{overlap}/{method}"] = summary
            print(size, method, {k: round(v, 4) for k, v in summary.items() if k != "cases"}, flush=True)
    with args.out.open("x", encoding="utf8") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
