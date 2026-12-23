"""CPU-only table solver replay. References are never loaded."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.stage9_solver import solve
from app.stage9_tables import extract_tables


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    local = Path(os.environ["LOCALAPPDATA"])
    source = local / "TenderAI-stage7"
    questions = json.loads((source / "questions.json").read_text(encoding="utf-8-sig"))
    questions += json.loads((local / "TenderAI-stage8/extra-questions.json").read_text(encoding="utf-8-sig"))
    questions += json.loads((local / "TenderAI-stage9/questions.json").read_text(encoding="utf-8-sig"))
    documents = sorted({r["document"] for r in questions if r.get("document")})
    tables = {name: extract_tables(source / name, name, procedure_id=next(
        r["procedure"] for r in questions if r.get("document") == name)) for name in documents}
    results = []
    for item in questions:
        # Unscoped queries search the whole pilot corpus, with ambiguity retained.
        scope = item.get("document")
        rows = tables.get(scope, []) if scope else [r for group in tables.values() for r in group]
        result = solve(item["question"], rows, document_id=scope, procedure_id=item.get("procedure"))
        results.append({"id": item["id"], "question": item["question"], "table_solver": result,
                        "coverage": "table" if result["status"] == "answered" else "abstain"})
    args.output.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
    print(f"{len(results)} questions; {sum(r['coverage'] == 'table' for r in results)} answered")


if __name__ == "__main__":
    main()
