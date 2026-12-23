"""Compare saved extraction predictions against the reviewed development set.

Run from the repository root. Predictions use the V3 archive JSONL format.
No model is loaded and stored scores are never trusted.
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from finetune.metrics import aggregate, score_one
DEFAULT_DATA = ROOT / "data/finetune/test_real.jsonl"
DEFAULT_BASELINE = ROOT / "outputs/v3-real-eval-a66b56aa4b/predictions.jsonl"


def read_rows(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_references(path):
    rows = read_rows(path)
    references = {}
    for index, row in enumerate(rows):
        meta = row["metadata"]
        if meta.get("origin") != "real_document" or meta.get("review", {}).get("status") != "human_verified":
            raise ValueError(f"Unreviewed or non-real reference at {index}")
        ident = meta["id"]
        if ident in references:
            raise ValueError(f"Duplicate reference {ident}")
        if not all(meta.get(key) for key in ("procedure", "document", "page")):
            raise ValueError(f"Incomplete provenance for {ident}")
        references[ident] = {
            "index": index, **{key: meta[key] for key in ("procedure", "document", "page")},
            "reference": json.loads(row["messages"][-1]["content"]),
        }
    if not references:
        raise ValueError("Empty reference set")
    return references


def load_predictions(path, label, references):
    selected = {}
    for row in read_rows(path):
        if row.get("model") != label:
            continue
        ident = row["id"]
        if ident not in references or ident in selected:
            raise ValueError(f"Unknown or duplicate prediction {ident}")
        ref = references[ident]
        for key in ("index", "procedure", "document", "page", "reference"):
            if row.get(key) != ref[key]:
                raise ValueError(f"Reference mismatch for {ident}: {key}")
        if not isinstance(row.get("raw_output"), str):
            raise ValueError(f"Missing raw output for {ident}")
        selected[ident] = score_one(row["raw_output"], ref["reference"])
    if selected.keys() != references.keys():
        raise ValueError(f"Incomplete {label} predictions: {sorted(references.keys() - selected.keys())}")
    return selected


def error_tags(score):
    tags = []
    for key in ("json_valid", "schema_valid", "type", "scope", "mandatory", "null_correct", "logic_correct", "exact"):
        if not score[key]:
            tags.append(key)
    if score["core_tp"] < score["core_ref"]:
        tags.append("missing_core")
    if score["core_tp"] < score["core_pred"]:
        tags.append("extra_core")
    if score["atom_tp"] < score["core_tp"]:
        tags.append("qualifier_mismatch")
    return tags


def compare(references, baseline, candidate):
    per_case = []
    for ident in references:
        before, after = baseline[ident], candidate[ident]
        per_case.append({
            "id": ident, "procedure": references[ident]["procedure"],
            "baseline_errors": error_tags(before), "candidate_errors": error_tags(after),
            "baseline": before, "candidate": after,
        })
    first = aggregate(list(baseline.values()))
    second = aggregate(list(candidate.values()))
    return {
        "evaluation_role": "development_comparison",
        "limitations": [
            "The reviewed real examples have been inspected during development.",
            "An independent procedure-held-out approved test set is not established.",
            "Scores measure reference agreement, not legal eligibility.",
        ],
        "procedures": sorted({r["procedure"] for r in references.values()}),
        "baseline": first, "candidate": second,
        "delta": {key: round(second[key] - first[key], 4) for key in first if key != "n"},
        "baseline_error_counts": dict(Counter(tag for row in per_case for tag in row["baseline_errors"])),
        "candidate_error_counts": dict(Counter(tag for row in per_case for tag in row["candidate_errors"])),
        "cases": per_case,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    parser.add_argument("--baseline-label", default="v3")
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--candidate-label", default="v4")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    refs = load_references(args.data)
    result = compare(refs, load_predictions(args.baseline, args.baseline_label, refs),
                     load_predictions(args.candidate, args.candidate_label, refs))
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        args.out.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
