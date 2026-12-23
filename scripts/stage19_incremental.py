"""Offline incremental comparison over saved Stage 19 predictions."""
import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.stage19_replay import private_path, load_json
from scripts.stage16_replay import read_rows

SCOPE = ("document_id", "procedure_id", "lot_id", "version")


def read_limited(path):
    path = Path(path)
    if path.stat().st_size > 64 * 1024**2:
        raise ValueError("Input exceeds size limit")
    return path


def norm(value):
    return " ".join(str(value or "").casefold().split())


def incremental(baseline, candidate, scope, pages):
    result = {"output": baseline, "origin": "stage17", "baseline_unverified": True}
    if not isinstance(baseline, dict) or baseline.get("status") == "answered":
        return result
    if baseline.get("guard_reason") not in (None, "unknown_intent", "missing_field", "no_typed_field"):
        return result
    explicit = baseline.get("insufficient") is True or baseline.get("status") == "abstain"
    text = norm(baseline.get("answer"))
    if not explicit or (text and not re.fullmatch(r"in(?:s)?sufficient evidence[.!]?", text)):
        return result
    if (not isinstance(candidate, dict) or candidate.get("status") != "answered"
            or candidate.get("guard_reason") != "scoped_typed_field"
            or candidate.get("inherited_unverified") or not candidate.get("sources")
            or not candidate.get("answer")):
        return result
    if not all(k in scope for k in SCOPE) or not scope["document_id"] or not scope["procedure_id"]:
        return result
    for source in candidate["sources"]:
        if not isinstance(source, dict) or any(source.get(k) != scope[k] for k in SCOPE):
            return result
        quote = norm(source.get("quote"))
        if not quote or quote not in pages.get(source.get("page"), ""):
            return result
    return {"output": candidate, "origin": "stage19_minilm", "baseline_unverified": False}


def main():
    p = argparse.ArgumentParser()
    for name in ("predictions", "questions", "index-dir", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    dest = private_path(a.output)
    rows = read_rows(read_limited(a.predictions))
    questions = load_json(read_limited(a.questions))
    manifest = load_json(a.index_dir / "manifest.json")
    if len({q["id"] for q in questions}) != len(questions) or set(rows) != {q["id"] for q in questions}:
        raise ValueError("Question IDs differ")
    page_cache, outputs = {}, []
    for q in questions:
        row = rows[q["id"]]
        if row["question"] != q["question"]:
            raise ValueError("Question mismatch")
        entry = manifest[q["document"]]
        scope = entry["scope"]
        path = Path(entry["path"]).resolve()
        if path.parent != a.index_dir.resolve() or scope["procedure_id"] != q["procedure"]:
            raise ValueError("Index scope mismatch")
        if path not in page_cache:
            pages = {}
            for line in read_limited(path).read_text(encoding="utf8").splitlines():
                item = json.loads(line)
                if item.get("kind") == "page" and all(item.get(k) == scope[k] for k in SCOPE):
                    pages[item["page"]] = norm(item.get("text"))
            page_cache[path] = pages
        result = incremental(row["stage17"], row["minilm"], scope, page_cache[path])
        outputs.append(dict(id=q["id"], question=q["question"], **result))
    with dest.open("x", encoding="utf8") as out:
        for row in outputs:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Compared {len(outputs)} saved predictions")


if __name__ == "__main__":
    main()
