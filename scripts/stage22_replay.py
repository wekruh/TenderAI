"""CPU-only paired replay over saved Stage 19 answers and scoped indexes.

No references, labels, models, or PDF downloads are used by this runner.
"""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.stage19_replay import load_json, private_path
from scripts.stage17_replay import read_limited
from scripts.stage16_replay import read_rows

SCOPE = ("document_id", "procedure_id", "lot_id", "version")


def run_case(question, baseline, scope, index, verify, *, targeted=False):
    """Compare identical inputs; query once per cross-page setting."""
    if not isinstance(question, str) or not isinstance(baseline, dict):
        raise ValueError("Invalid question or baseline")
    if not all(k in scope for k in SCOPE) or not scope["document_id"] or not scope["procedure_id"]:
        raise ValueError("Incomplete source scope")
    local = index.query(question, scope, cross_page=False)
    joined = index.query(question, scope, cross_page=True)
    results = {"stage19": baseline}
    modes = [("scope", local), ("cross", joined), ("verify", joined)]
    if targeted:
        modes.append(("targeted", joined))
    for mode, query in modes:
        candidates = query.get("candidates")
        if not isinstance(candidates, list):
            raise ValueError("Invalid candidate response")
        result = verify(question, baseline, candidates, scope, index, mode=mode)
        if not isinstance(result, dict):
            raise ValueError("Invalid verification response")
        results[mode] = result
    results["diagnostics"] = {
        "same_page_candidates": len(local["candidates"]),
        "cross_page_candidates": len(joined["candidates"]),
        "same_page_reason": local.get("reason"),
        "cross_page_reason": joined.get("reason"),
    }
    return results


def replay(questions, baselines, manifest, index_dir, index_factory, verify, baseline_key,
           *, targeted=False):
    """Group by document to keep only one index in memory at a time."""
    if not isinstance(questions, list) or not questions:
        raise ValueError("Expected nonempty question list")
    projected = {}
    for item in questions:
        # The predictor receives only these fields, never reference annotations.
        q = {key: item[key] for key in ("id", "question", "document", "procedure")}
        if q["id"] in projected:
            raise ValueError("Duplicate question ID")
        projected[q["id"]] = q
    if set(projected) != set(baselines):
        raise ValueError("Question and baseline IDs differ")
    grouped = {}
    for q in projected.values():
        grouped.setdefault(q["document"], []).append(q)
    output = []
    for document, group in sorted(grouped.items()):
        entry = manifest[document]
        scope = dict(entry["scope"])
        path = Path(entry["path"]).resolve()
        if path.parent != Path(index_dir).resolve() or path.suffix != ".jsonl":
            raise ValueError("Index path escapes its directory")
        # Stage 19 manifests use the PDF digest as document_id and index name.
        digest = scope.get("document_id")
        if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or path.stem != digest or scope.get("sha256", digest) != digest):
            raise ValueError("Index digest identity mismatch")
        scope["sha256"] = digest
        if any(q["procedure"] != scope.get("procedure_id") for q in group):
            raise ValueError("Procedure mismatch")
        index = index_factory(read_limited(path))
        for q in group:
            prior = baselines[q["id"]]
            if prior.get("question") != q["question"]:
                raise ValueError("Question mismatch")
            baseline = prior.get(baseline_key)
            if not isinstance(baseline, dict):
                raise ValueError("Missing baseline output")
            output.append(dict(id=q["id"], question=q["question"],
                               **run_case(q["question"], baseline, scope, index, verify,
                                          targeted=targeted)))
        del index
    return sorted(output, key=lambda row: row["id"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, nargs="+", required=True)
    parser.add_argument("--baseline-key", choices=("stage19", "output"), required=True)
    parser.add_argument("--index-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--targeted", action="store_true",
                        help="Include the later targeted intervention as a separate arm")
    args = parser.parse_args()
    dest = private_path(args.output)
    questions = load_json(read_limited(private_path(args.questions)))
    index_dir = private_path(args.index_dir)
    manifest = load_json(read_limited(index_dir / "manifest.json"))
    baselines = {}
    for path in args.baseline:
        part = read_rows(read_limited(private_path(path)))
        if baselines.keys() & part.keys():
            raise ValueError("Duplicate baseline IDs")
        baselines.update(part)
    from app.stage22_scope import ScopeIndex
    from app.stage22_verify import verify
    rows = replay(questions, baselines, manifest, index_dir, ScopeIndex.from_path,
                  verify, args.baseline_key, targeted=args.targeted)
    with dest.open("x", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Replayed {len(rows)} paired records")


if __name__ == "__main__":
    main()
