"""Replay the Stage 14 guard over stored Stage 12/13 outputs without inference."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def replay(source, destination, refine):
    count = 0
    with Path(source).open(encoding="utf8") as inp, Path(destination).open("x", encoding="utf8") as out:
        for line in inp:
            row = json.loads(line)
            result = refine(row["question"], row["hybrid"], row["evidence"])
            out.write(json.dumps({**row, "stage14": result}, ensure_ascii=False) + "\n")
            count += 1
    return count


def main():
    from app.stage14_guard import refine
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(replay(args.source, args.output, refine))


if __name__ == "__main__":
    main()
