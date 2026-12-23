"""Independent paired CPU replay of frozen Stage 12 outputs and Stage 19 intents."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def replay_case(raw, prep, entry, intent):
    from app.stage14_guard import refine
    from app.stage16_evidence import select
    from app.stage17_answer import answer
    from app.stage19_answer import answer as index_answer
    from scripts.stage17_incremental import incremental as incremental17
    from scripts.stage19_incremental import incremental as incremental19
    q = raw["question"]
    meta = prep["row"]
    scope = entry["scope"]
    if (meta["question"] != q or meta["id"] != raw["id"]
            or meta["procedure"] != scope["procedure_id"]
            or raw["evidence"] != prep["evidence"]
            or (intent is not None and intent["question"] != q)):
        raise ValueError("Mismatched paired inputs")
    safe = {"row": {k: meta[k] for k in ("question", "procedure", "document")},
            "hits": prep["hits"], "evidence": prep["evidence"], "names": prep["names"]}
    stage14 = refine(q, raw["hybrid"], raw["evidence"])
    selected = select(q, raw["evidence"], safe)
    stage16 = selected if selected is not None else stage14
    stage17 = incremental17(q, raw["evidence"], safe, stage16, answer)["output"]
    rules = index_answer(q, entry["path"], scope)
    semantic = index_answer(q, entry["path"], scope, intent=intent.get("intent") if intent else None)
    pages = entry["pages"]
    combined = incremental19(stage17, semantic, scope, pages)
    return dict(id=raw["id"], question=q, stage12=raw["hybrid"], stage14=stage14,
                stage16=stage16, stage17=stage17, index_rules=rules, minilm=semantic,
                stage19=combined["output"], stage19_origin=combined["origin"])


def main():
    from scripts.stage19_replay import private_path, load_json
    from scripts.stage16_replay import read_rows
    from scripts.stage17_replay import read_limited
    from scripts.stage19_incremental import norm, SCOPE
    p = argparse.ArgumentParser()
    for name in ("results", "prepared", "index-dir", "intents", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1")
    dest = private_path(a.output)
    raw, prep, intents = [read_rows(read_limited(private_path(x)))
                          for x in (a.results, a.prepared, a.intents)]
    if set(raw) != set(prep) or set(raw) != set(intents):
        raise ValueError("Paired IDs differ")
    index_dir = private_path(a.index_dir)
    manifest = load_json(index_dir / "manifest.json")
    cache = {}
    with dest.open("x", encoding="utf8") as out:
        for key in sorted(raw):
            entry = dict(manifest[prep[key]["row"]["document"]])
            path = Path(entry["path"]).resolve()
            if path.parent != index_dir:
                raise ValueError("Index outside directory")
            if path not in cache:
                pages = {}
                with read_limited(path).open(encoding="utf8") as stream:
                    for line in stream:
                        item = json.loads(line)
                        if item["kind"] == "page" and all(item.get(k) == entry["scope"][k] for k in SCOPE):
                            pages[item["page"]] = norm(item["text"])
                cache[path] = pages
            entry["pages"] = cache[path]
            out.write(json.dumps(replay_case(raw[key], prep[key], entry, intents[key]),
                                 ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
