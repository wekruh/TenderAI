"""Check V7 synthetic groups, literal evidence and held-out overlap."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from finetune.schema import validate_target
from finetune.synthetic_v7 import COUNTS


def norm(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def leaves(expr):
    if not expr:
        return []
    if expr.get("op") in ("and", "or"):
        return [leaf for arg in expr["args"] for leaf in leaves(arg)]
    if expr.get("op") == "not":
        return leaves(expr["arg"])
    return [expr]


def audit(rows, prior):
    errors, groups, counts = [], defaultdict(list), Counter()
    prior_text = {norm(r["messages"][1]["content"].removeprefix("Excerpt:\n")
                       if "messages" in r else r.get("text", ""))
                  for r in prior}
    prior_procs = {r.get("metadata", {}).get("procedure") for r in prior}
    seen = set()
    for row in rows:
        m = row["metadata"]
        text = row["messages"][1]["content"].removeprefix("Excerpt:\n")
        t = json.loads(row["messages"][-1]["content"])
        key = norm(text)
        counts[m["family"]] += 1
        groups[m["contrast_id"]].append((text, t))
        if key in seen or key in prior_text or m["procedure"] in prior_procs:
            errors.append("duplicate_or_prior_overlap")
        seen.add(key)
        if m.get("source_kind") != "synthetic" or validate_target(t):
            errors.append("invalid_schema_or_origin")
        for leaf in leaves(t.get("expression")):
            value = leaf.get("value")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if not re.search(rf"(?<!\d){re.escape(str(value))}(?!\d)", text.replace(",", "")):
                    errors.append("missing_numeric_value")
            elif isinstance(value, str) and norm(value) not in key:
                errors.append("missing_text_value")
            for attr in ("currency", "window_years", "domain", "role"):
                if attr in leaf and norm(str(leaf[attr]).replace("_", " ")) not in key:
                    errors.append("missing_" + attr)
        if m["family"] == "negative" and ("not required" in text) != (t["expression"] is None):
            errors.append("negative_mismatch")
    if dict(counts) != COUNTS:
        errors.append("family_counts")
    for group in groups.values():
        if len(group) not in (2, 3) or len({norm(t) for t, _ in group}) != len(group):
            errors.append("invalid_contrast_group")
        if len({json.dumps(t, sort_keys=True) for _, t in group}) < 2:
            errors.append("no_target_contrast")
    return {"rows": len(rows), "groups": len(groups), "family_counts": dict(counts),
            "errors": dict(Counter(errors)), "prior_rows": len(prior)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--prior", type=Path, action="append", default=[])
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Keep reports outside the repository")
    prior = [row for p in args.prior for row in read(p)]
    report = audit(read(args.input), prior)
    report["input_sha256"] = hashlib.sha256(args.input.read_bytes()).hexdigest()
    with args.report.open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report))
    if report["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
