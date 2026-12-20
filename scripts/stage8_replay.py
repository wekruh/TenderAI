"""Replay the Stage 8 price screen on saved generations without loading a model."""
import argparse
import json
from pathlib import Path
from app.stage8_layout import check_price_support


def screen_record(record):
    bound = record["stage8"]
    requested = str(record.get("requested_id") or "").strip("[] ")
    evidence = [e for e in record["evidence"] if e.get("id") == requested]
    if not bound.get("accepted"):
        return dict(bound)
    ok, reason = check_price_support(record.get("answer", ""), evidence)
    if not ok:
        return {"accepted": False, "reason": reason, "answer": "", "sources": []}
    return dict(bound, price_screen=reason)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.input.open(encoding="utf8") as src, args.output.open("x", encoding="utf8") as dst:
        for line in src:
            row = json.loads(line)
            dst.write(json.dumps({"id": row["id"], "stage8_screened": screen_record(row)},
                                 ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
