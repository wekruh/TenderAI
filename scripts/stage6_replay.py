"""Replay cached Stage 5 outputs without model inference or reference answers."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def parse_variant(raw, variant):
    if variant == "B":
        ids = re.findall(r"\[(E\d+)\]", raw)
        answer = re.sub(r"\[E\d+\]", "", raw).strip()
        return answer, ids[0] if len(ids) == 1 else None
    if variant == "C":
        try:
            obj = json.loads(raw)
            return str(obj.get("answer", "")), None
        except (ValueError, AttributeError):
            return "", None
    return raw, None


def replay(rows):
    from app.stage6_verify import verify_answer
    results = []
    for row in rows:
        evidence = [dict(b, id=f"E{i}") for i, b in enumerate(row["blocks"], 1)]
        variants = {}
        for variant, record in row["variants"].items():
            answer, requested = parse_variant(record["raw"], variant)
            start = time.perf_counter()
            verdict = verify_answer(answer, evidence, requested_id=requested, question=row["q"])
            variants[variant] = {"answer": answer, "requested_id": requested,
                                 "verdict": verdict, "seconds": time.perf_counter()-start}
        results.append({"id": row["id"], "variants": variants})
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    rows = json.loads(args.input.read_text(encoding="utf8"))
    args.output.write_text(json.dumps(replay(rows), ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
