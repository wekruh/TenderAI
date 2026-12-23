"""Recover source context for unreviewed drafts without changing labels."""
import argparse
import hashlib
import json
from pathlib import Path


def recover(rows):
    from pypdf import PdfReader
    cache = {}
    result = []
    for row in rows:
        path = Path(row["document_path"])
        if path not in cache:
            if hashlib.sha256(path.read_bytes()).hexdigest() != row["sha256"]:
                raise ValueError("PDF hash mismatch")
            cache[path] = [" ".join((p.extract_text() or "").split()) for p in PdfReader(path).pages]
        pages = cache[path]
        page = row["page"]
        if not 1 <= page <= len(pages):
            raise ValueError("Invalid page")
        text = pages[page - 1]
        excerpt = " ".join(row["excerpt"].split())
        start = text.find(excerpt)
        result.append({**row, "context_status": "found" if start >= 0 else "unresolved",
                       "before": text[max(0, start - 800):start] if start >= 0 else "",
                       "after": text[start + len(excerpt):start + len(excerpt) + 800] if start >= 0 else "",
                       "previous_page_tail": pages[page - 2][-400:] if page > 1 else "",
                       "next_page_head": pages[page][:400] if page < len(pages) else "",
                       "training_approved": False})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Keep source context outside the repository")
    rows = [json.loads(x) for x in args.input.read_text(encoding="utf8").splitlines() if x.strip()]
    if any(r.get("review_status") != "unreviewed" or r.get("training_approved") is not False for r in rows):
        raise ValueError("Only unreviewed drafts accepted")
    result = recover(rows)
    with args.out.open("x", encoding="utf8") as f:
        for row in result:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Context found {sum(r['context_status'] == 'found' for r in result)}/{len(result)}")


if __name__ == "__main__":
    main()
