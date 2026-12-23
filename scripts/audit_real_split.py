"""Audit real extraction split readiness without changing review states or data."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def rows(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def excerpt(row):
    return next(m["content"] for m in row["messages"] if m["role"] == "user")


def normalized(text):
    return " ".join(re.findall(r"[^\W\d_]+", text.casefold(), flags=re.UNICODE))


def shingles(text, size=8):
    words = normalized(text).split()
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


def audit(development, candidates):
    seen_ids = {r["metadata"]["id"] for r in development}
    procedures = {r["metadata"].get("procedure") for r in development}
    texts = {normalized(excerpt(r)) for r in development}
    grams = set().union(*(shingles(excerpt(r)) for r in development))
    results = []
    candidate_ids = set()
    for row in candidates:
        meta = row["metadata"]
        reasons = []
        ident = meta.get("id")
        if not ident or ident in seen_ids or ident in candidate_ids:
            reasons.append("missing_or_repeated_id")
        candidate_ids.add(ident)
        review = meta.get("review") or {}
        if meta.get("origin") != "real_document":
            reasons.append("not_real")
        if review.get("status") != "human_verified" or not review.get("reviewer") or not review.get("reviewed_at"):
            reasons.append("missing_named_human_review")
        if not all(meta.get(k) for k in ("procedure", "document", "page")):
            reasons.append("missing_provenance")
        if meta.get("procedure") in procedures:
            reasons.append("procedure_seen_in_development")
        text = excerpt(row)
        if normalized(text) in texts:
            reasons.append("normalized_duplicate")
        if shingles(text) & grams:
            reasons.append("shared_8word_shingle")
        results.append({"id": ident, "reasons": reasons})
    return {
        "development_count": len(development),
        "development_procedures": sorted(p for p in procedures if p),
        "candidate_count": len(candidates),
        "screened_candidate_count": sum(not r["reasons"] for r in results),
        "independent_test_approved": False,
        "note": "Screening cannot establish independent review or absence of all training leakage. Check training provenance and source versions before approval.",
        "candidates": results,
    }


def training_overlap(development, training):
    """Flag textual overlap and shared real procedures across a training file."""
    by_text = {}
    by_shingle = {}
    procedures = set()
    for index, row in enumerate(training):
        meta = row.get("metadata", {})
        if meta.get("procedure"):
            procedures.add(meta["procedure"])
        text = excerpt(row)
        by_text.setdefault(normalized(text), set()).add(index)
        for gram in shingles(text):
            by_shingle.setdefault(gram, set()).add(index)
    result = []
    for row in development:
        meta = row["metadata"]
        text = excerpt(row)
        matches = set().union(*(by_shingle.get(g, set()) for g in shingles(text)))
        result.append({
            "id": meta["id"],
            "procedure_in_training": bool(meta.get("procedure") and meta["procedure"] in procedures),
            "normalized_duplicate_rows": len(by_text.get(normalized(text), set())),
            "shared_8word_shingle_rows": len(matches),
        })
    return {
        "training_count": len(training),
        "training_rows_with_procedure": sum(bool(r.get("metadata", {}).get("procedure")) for r in training),
        "development_matches": result,
        "note": "Missing synthetic procedure metadata prevents procedure-level verification. Text screening is heuristic and removes numbers.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", type=Path, default=ROOT / "data/finetune/test_real.jsonl")
    parser.add_argument("--candidates", type=Path, help="Optional separately reviewed real candidates in messages JSONL format")
    parser.add_argument("--training", type=Path, help="Optional training messages JSONL for overlap screening")
    args = parser.parse_args()
    development = rows(args.development)
    result = audit(development, rows(args.candidates) if args.candidates else [])
    if args.training:
        result["training_overlap"] = training_overlap(development, rows(args.training))
    print(json.dumps(result,
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
