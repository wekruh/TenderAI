"""Verify source evidence and partition screens for unreviewed drafts."""
import argparse
import hashlib
import json
import re
from difflib import SequenceMatcher
from pathlib import Path

from finetune.schema import validate_target
from scripts.refine_v6_drafts import check_source_support


def normalize(text):
    return " ".join(text.split()).casefold()


def validate(rows):
    from pypdf import PdfReader
    cache = {}
    errors = []
    seen = set()
    for row in rows:
        ident = row.get("id")
        if ident in seen:
            errors.append((ident, "duplicate_id"))
        seen.add(ident)
        if (row.get("review_status") != "unreviewed" or row.get("training_approved") is not False
                or row.get("rights") != "unknown"):
            errors.append((ident, "unexpected_approval_or_rights"))
        if validate_target(row.get("candidate")):
            errors.append((ident, "schema"))
        path = Path(row["document_path"])
        if path not in cache:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            cache[path] = digest, [normalize(p.extract_text() or "") for p in PdfReader(path).pages]
        digest, pages = cache[path]
        page = row["page"]
        if digest != row["sha256"] or not 1 <= page <= len(pages):
            errors.append((ident, "source_hash_or_page"))
        elif normalize(row["excerpt"]) not in pages[page - 1]:
            errors.append((ident, "excerpt_not_on_page"))
        if row.get("draft_note", "").startswith("Explicit pattern suggestion"):
            if not check_source_support(row["excerpt"], row["candidate"]):
                errors.append((ident, "numeric_support"))
    cross = 0
    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if a["tentative_partition"] != b["tentative_partition"]:
                if (a["procedure"] == b["procedure"] or a["sha256"] == b["sha256"]
                        or SequenceMatcher(None, normalize(a["excerpt"]), normalize(b["excerpt"])).ratio() > .8):
                    cross += 1
    return {"drafts": len(rows), "documents": len(cache), "errors": errors,
            "cross_partition_overlap": cross, "training_approved": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding="utf8").splitlines() if line.strip()]
    result = validate(rows)
    print(json.dumps(result, indent=2))
    if result["errors"] or result["cross_partition_overlap"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
