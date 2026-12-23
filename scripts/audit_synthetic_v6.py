"""Check the released synthetic V6-A corpus against pinned splits."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import validate_target
from finetune.synthetic_v6 import normalized


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.corpus / "manifest.json").read_text(encoding="utf8"))
    splits = {}
    for name, count in (("train", 2500), ("valid", 100)):
        path = args.corpus / f"{name}.jsonl"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest["splits"][name]["sha256"]
        rows = read(path)
        assert len(rows) == count
        assert all(not validate_target(json.loads(r["messages"][-1]["content"])) for r in rows)
        assert all(r["metadata"]["origin"] in
                   ("synthetic_template", "synthetic_handwritten", "synthetic_v6_authored") for r in rows)
        splits[name] = rows
    text = lambda r: normalized(r["messages"][1]["content"])
    train, valid = splits["train"], splits["valid"]
    assert len(set(map(text, train))) == 2500
    assert len(set(map(text, valid))) == 100
    assert not set(map(text, train)) & set(map(text, valid))
    new = [r for r in train if r["metadata"]["v6_origin"] == "new_v6"]
    assert len(new) == 1250
    for key in ("family", "procedure", "template"):
        assert not ({r["metadata"][key] for r in new} & {r["metadata"][key] for r in valid})
    for path in (ROOT / "data/finetune/v4/valid.jsonl",
                 ROOT / "data/finetune/v4/test_synthetic.jsonl",
                 ROOT / "data/finetune/test_real.jsonl"):
        assert not set(map(text, read(path))) & (set(map(text, train)) | set(map(text, valid)))
    print("PASS: counts, hashes, origins, schema, uniqueness, held-out overlap and new-family isolation")


if __name__ == "__main__":
    main()
