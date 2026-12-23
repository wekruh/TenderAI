"""Check reviewed extraction excerpts against pinned source PDFs without changing labels."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evaluation.cases import normalize, page_text
from scripts.compare_real_extraction import DEFAULT_DATA, load_references, read_rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    args = parser.parse_args()
    load_references(args.data)
    manifest = json.loads((ROOT / "docs/SOURCE_DOCUMENTS.json").read_text(encoding="utf-8"))
    files = {Path(entry["path"]).stem: entry for entry in manifest}
    checked = set()
    errors = []
    rows = read_rows(args.data)
    for row in rows:
        meta = row["metadata"]
        entry = files.get(meta["document"])
        if not entry:
            errors.append(f"{meta['id']}: source absent from manifest")
            continue
        path = ROOT / entry["path"]
        if not path.is_file():
            errors.append(f"{meta['id']}: source PDF missing")
            continue
        if path not in checked:
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                errors.append(f"{meta['id']}: source hash mismatch")
                continue
            checked.add(path)
        text = next(m["content"] for m in row["messages"] if m["role"] == "user")
        if not text.startswith("Excerpt:\n"):
            errors.append(f"{meta['id']}: unexpected excerpt format")
            continue
        try:
            page = page_text(path, meta["page"])
        except (IndexError, ValueError):
            errors.append(f"{meta['id']}: page unavailable")
            continue
        if normalize(text.removeprefix("Excerpt:\n")) not in normalize(page):
            errors.append(f"{meta['id']}: excerpt not found on recorded page")
    print(json.dumps({"rows": len(rows), "sources_checked": len(checked), "errors": errors}, indent=2))
    return bool(errors)


if __name__ == "__main__":
    sys.exit(main())
