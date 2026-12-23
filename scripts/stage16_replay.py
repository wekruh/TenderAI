"""CPU-only replay of Stage 16 evidence handling on private cached Stage 15 rows."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read_rows(path):
    rows = {}
    with Path(path).open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            key = row.get("id") or row.get("row", {}).get("id")
            if not key or key in rows:
                raise ValueError("Missing or duplicate record ID")
            rows[key] = row
    if not rows:
        raise ValueError("Empty input")
    return rows


def replay(results, prepared, baseline, select, verify):
    if set(results) != set(prepared) or set(results) != set(baseline):
        raise ValueError("Input ID sets differ")
    output = []
    for key in sorted(results):
        raw, prep, old = results[key], prepared[key], baseline[key]
        meta = prep["row"]
        if raw["question"] != meta["question"] or raw["question"] != old["question"]:
            raise ValueError("Question mismatch")
        if raw["evidence"] != prep["evidence"] or raw["evidence"] != old["evidence"]:
            raise ValueError("Evidence mismatch")
        # Only source metadata and retrieved passages are exposed to predictors.
        safe = {"row": {k: meta[k] for k in ("question", "procedure", "document")},
                "hits": prep["hits"], "evidence": prep["evidence"], "names": prep["names"]}
        question, evidence = raw["question"], raw["evidence"]
        original = old["stage14"]
        selected = select(question, evidence, safe)
        selection = selected if selected is not None else original
        verified = verify(question, original, evidence, safe)
        combined = verify(question, selection, evidence, safe)
        output.append({"id": key, "question": question, "stage14": original,
                       "selection": selection, "verification": verified,
                       "combined": combined})
    return output


def read_prepared(paths):
    merged = {}
    for path in paths:
        part = read_rows(path)
        if merged.keys() & part.keys():
            raise ValueError("Duplicate prepared IDs across files")
        merged.update(part)
    return merged


def main():
    from app.stage16_evidence import select
    from app.stage16_verify import verify
    parser = argparse.ArgumentParser()
    for name in ("results", "baseline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--prepared", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    dest = args.output.resolve()
    if dest.is_relative_to(ROOT):
        raise ValueError("Private output must be outside the repository")
    rows = replay(read_rows(args.results), read_prepared(args.prepared),
                  read_rows(args.baseline), select, verify)
    with dest.open("x", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Replayed {len(rows)} records")


if __name__ == "__main__":
    main()
