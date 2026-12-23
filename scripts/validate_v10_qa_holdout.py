"""Check local frozen QA source provenance without printing reference text."""

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.qa_v10_evaluation import assert_disjoint, file_sha256, validate_questions


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def normalize(text):
    return re.sub(r"\s+", " ", text).strip()


def validate_sources(questions, references):
    from pypdf import PdfReader

    ids = validate_questions(questions)
    if len(references) != len(ids) or {r["id"] for r in references} != ids:
        raise ValueError("Reference IDs do not match question IDs")
    by_id = {r["id"]: r for r in references}
    readers = {}
    for q in questions:
        ref = by_id[q["id"]]
        if ref["procedure"] != q["procedure"] or ref["source_sha256"] != q["sha256"]:
            raise ValueError("Reference provenance mismatch: " + q["id"])
        if q["file"] not in readers:
            readers[q["file"]] = PdfReader(q["file"])
        reader = readers[q["file"]]
        page = ref["page"]
        if type(page) is not int or not 1 <= page <= len(reader.pages):
            raise ValueError("Invalid physical PDF page: " + q["id"])
        quote = normalize(ref["quote"])
        text = normalize(reader.pages[page - 1].extract_text() or "")
        if not quote or quote not in text or not ref.get("expected"):
            raise ValueError("Quote or expected answer missing: " + q["id"])
    return {"questions": len(ids), "procedures": len({q["procedure"] for q in questions}),
            "source_files": len(readers)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--questions", required=True)
    parser.add_argument("--references", required=True)
    parser.add_argument("--exclude-questions", action="append", default=[],
                        help="Question or training provenance manifest to exclude")
    args = parser.parse_args()
    questions, refs = load(args.questions), load(args.references)
    result = validate_sources(questions, refs)
    for other in args.exclude_questions:
        assert_disjoint(questions, load(other))
    result.update(questions_sha256=file_sha256(args.questions),
                  references_sha256=file_sha256(args.references),
                  excluded_manifests=len(args.exclude_questions))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
