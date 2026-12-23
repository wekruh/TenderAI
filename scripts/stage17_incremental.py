"""Development-only incremental experiment over frozen Stage 16 outputs."""
import argparse
import json
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def incremental(question, evidence, prepared, baseline, retry):
    """Preserve baseline unless it is an unambiguous C+ abstention."""
    result = {"output": baseline, "origin": "stage16", "baseline_unverified": True}
    if not isinstance(baseline, dict):
        return result
    # C+ may omit status. A truthy answer alone does not establish abstention.
    if (baseline.get("route") != "cplus" or baseline.get("insufficient") is not True
            or baseline.get("guard_reason") or baseline.get("status") == "answered"):
        return result
    text = str(baseline.get("answer") or "").strip()
    if text and not re.fullmatch(r"in(?:s)?sufficient evidence[.!]?", text, re.I):
        return result
    candidate = retry(question, evidence, prepared, mode="retry")
    if (candidate.get("status") == "answered" and candidate.get("guard_reason") == "typed_field"
            and candidate.get("sources")):
        return {"output": candidate, "origin": "stage17_retry", "baseline_unverified": False}
    return result


def main():
    from scripts.stage16_replay import read_rows, read_prepared
    from scripts.stage17_replay import read_limited
    from app.stage16_evidence import select
    from app.stage17_answer import answer
    parser = argparse.ArgumentParser()
    for name in ("results", "baseline", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--prepared", required=True, nargs="+", type=Path)
    args = parser.parse_args()
    dest = args.output.resolve()
    if dest.is_relative_to(ROOT):
        raise ValueError("Private output must be outside repository")
    for path in [args.results, args.baseline, *args.prepared]:
        read_limited(path)
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    from app.stage17_intent import semantic_available
    if not semantic_available():
        raise RuntimeError("NumPy semantic routing unavailable")
    raw, old = read_rows(args.results), read_rows(args.baseline)
    prepared = read_prepared(args.prepared)
    if set(raw) != set(old) or set(raw) != set(prepared):
        raise ValueError("Input ID sets differ")
    output = []
    for key in sorted(raw):
        row, prior, prep = raw[key], old[key], prepared[key]
        meta = prep["row"]
        if (row["question"] != prior["question"] or row["question"] != meta["question"]
                or row["evidence"] != prior["evidence"] or row["evidence"] != prep["evidence"]):
            raise ValueError("Input content mismatch")
        safe = {"row": {k: meta[k] for k in ("question", "procedure", "document")},
                "hits": prep["hits"], "evidence": prep["evidence"], "names": prep["names"]}
        chosen = select(row["question"], row["evidence"], safe)
        baseline = chosen if chosen is not None else prior["stage14"]
        result = incremental(row["question"], row["evidence"], safe, baseline, answer)
        output.append(dict(id=key, question=row["question"], baseline_source=(
            "stage16_selector" if chosen is not None else "stage14"), **result))
    with dest.open("x", encoding="utf8") as stream:
        for row in output:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Replayed {len(output)} development records")


if __name__ == "__main__":
    main()
