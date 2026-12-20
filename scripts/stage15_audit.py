"""Check frozen evaluation input integrity without loading models or PDFs."""
import argparse
import hashlib
import json
from pathlib import Path


def audit(rows, root, references, prior_hashes=()):
    root = Path(root).resolve()
    errors = []
    ids = set()
    documents = {}
    for row in rows:
        key = row.get("id")
        if not key or key in ids:
            errors.append(f"Missing or duplicate id {key}")
        ids.add(key)
        if not row.get("question") or not row.get("procedure"):
            errors.append(f"Missing question or procedure {key}")
        name = row.get("document", "")
        path = (root / name).resolve()
        if path.parent != root or path.suffix.lower() != ".pdf" or not path.is_file():
            errors.append(f"Invalid PDF {key}")
            continue
        if name not in documents:
            documents[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if documents[name] in prior_hashes:
            errors.append(f"Previously seen PDF {key}")
    if set(references) != ids:
        errors.append("Reference IDs differ from question IDs")
    return {"questions": len(rows), "documents": len(documents),
            "sha256": documents, "errors": sorted(set(errors))}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    parser.add_argument("--prior-hashes", type=Path)
    args = parser.parse_args()
    rows = json.loads(args.questions.read_text(encoding="utf-8-sig"))
    refs = json.loads(args.references.read_text(encoding="utf-8-sig"))
    prior = json.loads(args.prior_hashes.read_text(encoding="utf-8-sig")) if args.prior_hashes else []
    result = audit(rows, args.questions.parent, refs, set(prior))
    print(json.dumps(result, indent=2))
    return int(bool(result["errors"]))


if __name__ == "__main__":
    raise SystemExit(main())
