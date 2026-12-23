"""Verify a local demo question manifest and its separate source references."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(questions, references):
    from pypdf import PdfReader

    refs = {r["id"]: r for r in references}
    if len(refs) != len(references) or len({q["id"] for q in questions}) != len(questions):
        raise ValueError("Duplicate question or reference IDs")
    if set(refs) != {q["id"] for q in questions}:
        raise ValueError("Question and reference IDs differ")
    pages = {}
    for q in questions:
        path = Path(q["file"])
        if path not in pages:
            if hashlib.sha256(path.read_bytes()).hexdigest() != q["sha256"]:
                raise ValueError("Source checksum mismatch")
            pages[path] = len(PdfReader(path).pages)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != q["sha256"]:
            raise ValueError("Inconsistent source checksum")
        if not 1 <= refs[q["id"]]["page"] <= pages[path]:
            raise ValueError("Reference page out of bounds")
    return len(questions), len(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", type=Path, required=True)
    parser.add_argument("--references", type=Path, required=True)
    args = parser.parse_args()
    questions = json.loads(args.questions.read_text(encoding="utf8"))
    references = json.loads(args.references.read_text(encoding="utf8"))
    count, documents = verify(questions, references)
    print(f"Verified {count} question references across {documents} source PDFs.")


if __name__ == "__main__":
    main()
