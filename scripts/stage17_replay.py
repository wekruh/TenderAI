"""CPU-only Stage 17 replay. Reference labels are never loaded by this runner."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def read_limited(path, limit=64 * 1024**2):
    path = Path(path)
    if path.stat().st_size > limit:
        raise ValueError("Input exceeds CPU replay size limit")
    return path


def run_case(question, evidence, prepared, original, select, answer):
    selected = select(question, evidence, prepared)
    # Preserve the Stage 16 fallback on historical rows only.
    stage16 = selected if selected is not None else original
    output = {"stage16": stage16}
    for mode in ("rules", "semantic", "retry"):
        output[mode] = answer(question, evidence, prepared, mode=mode)
    from app.stage17_answer import hybrid
    output["hybrid"] = hybrid(question, evidence, prepared, stage16, mode="retry")
    return output


def historical(results, prepared, baseline, select, answer):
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
        safe = {"row": {k: meta[k] for k in ("question", "procedure", "document")},
                "hits": prep["hits"], "evidence": prep["evidence"], "names": prep["names"]}
        output.append(dict(id=key, question=raw["question"],
                           **run_case(raw["question"], raw["evidence"], safe,
                                      old["stage14"], select, answer)))
    return output


def fresh_cases(directory, select, answer):
    """Build the CPU knowledge index from frozen PDFs and questions only."""
    import hashlib
    from pypdf import PdfReader
    from app.stage12_kb import DocumentKB

    directory = Path(directory).resolve()
    questions = json.loads(read_limited(directory / "questions.json").read_text(encoding="utf8"))
    provenance = json.loads(read_limited(directory / "provenance.json").read_text(encoding="utf8"))
    if len(questions) > 200 or len(provenance) > 20:
        raise ValueError("Fresh input exceeds CPU replay limits")
    sources = {}
    kb = DocumentKB()
    try:
        for item in provenance:
            path = (directory / item["document"]).resolve()
            if path.parent != directory or path.suffix.lower() != ".pdf":
                raise ValueError("Invalid source path")
            digest = hashlib.sha256(read_limited(path).read_bytes()).hexdigest()
            if digest != item["sha256"] or item["document"] in sources:
                raise ValueError("Source hash or identity mismatch")
            pages = [page.extract_text() or "" for page in PdfReader(path).pages]
            kb.ingest(digest, pages, procedure_id=item["procedure"], version="source", sha256=digest)
            sources[item["document"]] = (digest, item["procedure"])
        output, prepared = [], []
        seen = set()
        for q in questions:
            if q["id"] in seen or q["document"] not in sources:
                raise ValueError("Duplicate question or unknown source")
            seen.add(q["id"])
            digest, procedure = sources[q["document"]]
            if q["procedure"] != procedure:
                raise ValueError("Procedure mismatch")
            evidence = kb.retrieve(q["question"], document_id=digest, limit=5,
                                   procedure_id=procedure, version="source")
            if any(e["document_id"] != digest or e["procedure_id"] != procedure for e in evidence):
                raise ValueError("Evidence scope mismatch")
            safe = {"row": {k: q[k] for k in ("question", "document", "procedure")},
                    "hits": [], "evidence": evidence}
            prepared.append(dict(id=q["id"], **safe))
            output.append(dict(id=q["id"], question=q["question"],
                               **run_case(q["question"], evidence, safe, None, select, answer)))
        return output, prepared
    finally:
        kb.close()


def main():
    from scripts.stage16_replay import read_rows, read_prepared
    from app.stage16_evidence import select
    from app.stage17_answer import answer
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path)
    parser.add_argument("--prepared", nargs="+", type=Path)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("--fresh", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    destination = args.output.resolve()
    if destination.is_relative_to(ROOT):
        raise ValueError("Private output must be outside repository")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_DATASETS_OFFLINE="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      OPENBLAS_NUM_THREADS="1")
    from app.stage17_intent import semantic_available
    if not semantic_available():
        raise RuntimeError("NumPy semantic routing unavailable")
    if args.fresh:
        if args.results or args.prepared or args.baseline:
            parser.error("Fresh and historical inputs are mutually exclusive")
        rows, prepared = fresh_cases(args.fresh, select, answer)
    else:
        if not (args.results and args.prepared and args.baseline):
            parser.error("Historical results, prepared and baseline are required")
        for path in [args.results, args.baseline, *args.prepared]:
            read_limited(path)
        rows = historical(read_rows(args.results), read_prepared(args.prepared),
                          read_rows(args.baseline), select, answer)
    with destination.open("x", encoding="utf8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    if args.fresh:
        with destination.with_suffix(".evidence.jsonl").open("x", encoding="utf8") as stream:
            for row in prepared:
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Replayed {len(rows)} records")


if __name__ == "__main__":
    main()
