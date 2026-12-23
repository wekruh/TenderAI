"""Exclude duplicate process flags and reserve independently sampled procedures."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def read_rows(path):
    return [json.loads(s) for s in path.read_text(encoding="utf8").splitlines() if s.strip()]


def finalize(rows, audit, samples):
    if audit["errors"] or audit["possible_reserved_alias_ids"]:
        raise ValueError("Source audit failed")
    if audit["rows"] != len(rows):
        raise ValueError("Audit count mismatch")
    reserved = {r["source"]["ocid"] for r in samples}
    if not reserved <= {r["source"]["ocid"] for r in rows}:
        raise ValueError("Unknown reserved procedure")
    aliases = {ocid for group in audit["same_buyer_title_groups"] for ocid in group}
    counts = Counter(r["text"].casefold() for r in rows)
    result = []
    for row in rows:
        ocid = row["source"]["ocid"]
        if row.get("training_approved") is not False or row.get("status") != "unreviewed":
            raise ValueError("Only unreviewed candidates are allowed")
        if ocid in aliases or counts[row["text"].casefold()] > 1:
            continue
        result.append(dict(row, partition="diagnostic_reserved" if ocid in reserved else "candidate_unassigned"))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("input", "audit", "sample", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Keep source records outside the repository")
    rows = read_rows(args.input)
    audit = json.loads(args.audit.read_text(encoding="utf8"))
    result = finalize(rows, audit, read_rows(args.sample))
    with args.out.open("x", encoding="utf8") as f:
        for row in result:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Review queue {len(result)}; SHA256 {hashlib.sha256(args.out.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
