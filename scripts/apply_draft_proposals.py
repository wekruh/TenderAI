"""Apply separately authored, unreviewed proposal notes to a local draft queue."""
import argparse
import hashlib
import json
from pathlib import Path
from finetune.schema import validate_target


def apply(rows, proposals):
    by_id = {p["id"]: p for p in proposals}
    if len(by_id) != len(proposals):
        raise ValueError("Duplicate proposal ID")
    output = []
    for row in rows:
        if row.get("review_status") != "unreviewed" or row.get("training_approved") is not False:
            raise ValueError("Only unreviewed drafts are accepted")
        p = by_id.pop(row["id"], None)
        if p is None:
            raise ValueError("Every draft requires a semantic disposition")
        if hashlib.sha256(row["excerpt"].encode()).hexdigest() != p["excerpt_sha256"]:
            raise ValueError("Excerpt changed")
        if p["disposition"] not in ("proposal", "context_or_incomplete", "noise"):
            raise ValueError("Unknown disposition")
        target = p.get("target")
        if target is not None and (p["disposition"] != "proposal" or validate_target(target)):
            raise ValueError("Invalid proposal")
        updated = dict(row)
        # Partial or misleading prior suggestions are cleared for human review.
        updated["candidate"] = target or dict(type=row["candidate"]["type"], scope="unknown",
                                               mandatory="unclear", expression=None)
        updated["draft_note"] = "AI semantic suggestion, unreviewed. " + p["note"]
        output.append((p["disposition"], updated))
    if by_id:
        raise ValueError("Unknown proposal IDs")
    priority = {"proposal": 0, "context_or_incomplete": 1, "noise": 2}
    return [row for _, row in sorted(output, key=lambda item: priority[item[0]])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("input", "proposals", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Output must be outside the repository")
    def read(path):
        return [json.loads(x) for x in path.read_text(encoding="utf8").splitlines() if x.strip()]
    rows = apply(read(args.input), read(args.proposals))
    with args.out.open("x", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
