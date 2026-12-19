"""Prepare isolated indexes and run the monitored V10 QA comparison locally."""

import argparse
import functools
import json
import os
from pathlib import Path
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from finetune.qa_v10_evaluation import (
    assert_disjoint, file_sha256, iter_evaluation, validate_questions,
)

HOLDOUT_SHA = "b04b8e94084d10747cd39b60274faa7dccfe84f7fee932e31442feff12ad5e25"
CODE = ("scripts/run_v10_qa_evaluation.py", "finetune/qa_v10_evaluation.py",
        "finetune/qa_v10_inference.py", "core/generation/experimental_verify.py",
        "core/generation/experimental_grounded.py", "core/generation/experimental_fallback.py",
        "core/generation/answer.py", "app/grounded_qa.py", "core/retrieval/search.py",
        "core/retrieval/focused.py", "core/ingestion/pipeline.py", "database/store.py",
        "database/schema.sql", "finetune/train_v10.py", "scripts/monitor_gpu_job.py",
        "core/models/local_model.py")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, data):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)


def offline():
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                      HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      ANONYMIZED_TELEMETRY="FALSE", DO_NOT_TRACK="1",
                      OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
                      OPENBLAS_NUM_THREADS="1", TOKENIZERS_PARALLELISM="false")


def inputs(local, training):
    paths = {
        "holdout": local / "TenderAI-v10-holdout/questions.json",
        "old": local / "TenderAI-c-regression80/questions.json",
        "new": local / "TenderAI-new30-audit/questions-frozen.json",
        "old_baseline": local / "TenderAI-c-regression80/C-plus.json",
        "new_baseline": local / "TenderAI-fresh-cplus/C-plus.json",
        "training_hashes": training / "hashes.json",
        "training_audit": training / "audit.json",
        "training_train": training / "train.jsonl",
        "training_valid": training / "valid.jsonl",
    }
    if file_sha256(paths["holdout"]) != HOLDOUT_SHA:
        raise ValueError("Holdout question manifest changed")
    hashes = read(paths["training_hashes"])
    for name in ("train", "valid", "audit"):
        key = "training_" + name
        if file_sha256(paths[key]) != hashes[name + (".json" if name == "audit" else ".jsonl")]:
            raise ValueError("Training manifest changed: " + key)
    holdout, old, new = (read(paths[k]) for k in ("holdout", "old", "new"))
    if (len(holdout), len(old), len(new)) != (30, 80, 30):
        raise ValueError("Unexpected evaluation set sizes")
    validate_questions(holdout + old + new)
    training_rows = []
    for key in ("training_train", "training_valid"):
        training_rows.extend(json.loads(line) for line in paths[key].read_text(encoding="utf-8").splitlines()
                             if line.strip())
    assert_disjoint(holdout, old + new)
    assert_disjoint(holdout + old + new, training_rows)
    baseline = read(paths["old_baseline"]) + read(paths["new_baseline"])
    if len(baseline) != 110 or {r["id"] for r in baseline} != {q["id"] for q in old + new}:
        raise ValueError("Regression baseline ID mismatch")
    return paths, holdout, old, new, {r["id"]: r for r in baseline}


def open_search(states, embed):
    """Open isolated state copies with one shared CPU embedding model."""
    import sentence_transformers
    from core.retrieval import search
    from database import store

    original_factory = sentence_transformers.SentenceTransformer
    original_root, original_connect, original_model = search.ROOT, search.connect, search.MODEL
    encoder = original_factory(str(embed), device="cpu", local_files_only=True)
    try:
        sentence_transformers.SentenceTransformer = lambda *args, **kwargs: encoder
        objects = []
        for state, db in states:
            search.ROOT = state
            search.connect = lambda db=db: store.connect(db)
            search.MODEL = str(embed)
            objects.append(search.Search())
        return objects
    finally:
        sentence_transformers.SentenceTransformer = original_factory
        search.ROOT, search.connect, search.MODEL = original_root, original_connect, original_model


def prepare(workspace, local, training, embed):
    if workspace.exists() or workspace.resolve().is_relative_to(ROOT):
        raise ValueError("Workspace must be new and outside the repository")
    if not embed.is_dir():
        raise ValueError("Local embedding model directory required")
    paths, holdout, _, _, _ = inputs(local, training)
    workspace.mkdir(parents=True)
    # Search may update Chroma bookkeeping. Never open the original indexes.
    shutil.copytree(local / "TenderAI-abcd-110/old-state", workspace / "old-state")
    shutil.copytree(local / "TenderAI-abcd-110/new-state", workspace / "new-state")
    from database import store
    from core.ingestion.pipeline import ingest
    state = workspace / "holdout-state"
    db = store.initialize(state / "data/processed/tenderai.sqlite")
    manifest = {entry["sha256"]: entry for entry in read(ROOT / "docs/SOURCE_DOCUMENTS.json")}
    try:
        for q in {q["sha256"]: q for q in holdout}.values():
            item = manifest[q["sha256"]]
            db.execute("INSERT OR IGNORE INTO procedures(id) VALUES (?)", (q["procedure"],))
            db.commit()
            did, _ = ingest(db, Path(q["file"]), item["url"], procedure_id=q["procedure"])
            if did != q["sha256"]:
                raise ValueError("Ingested source changed")
    finally:
        db.close()
    searcher = open_search([(state, state / "data/processed/tenderai.sqlite")], embed)[0]
    if not searcher.index("fixed"):
        raise ValueError("Empty holdout index")
    spec = {"local": str(local.resolve()), "training": str(training.resolve()),
            "embed": str(embed.resolve()), "inputs": {k: file_sha256(v) for k, v in paths.items()},
            "code": {name: file_sha256(ROOT / name) for name in CODE}}
    write(workspace / "prepared.json", spec)


def check_prepared(workspace):
    spec = read(workspace / "prepared.json")
    paths, holdout, old, new, baseline = inputs(Path(spec["local"]), Path(spec["training"]))
    if spec["inputs"] != {k: file_sha256(v) for k, v in paths.items()}:
        raise ValueError("Evaluation input changed after preparation")
    if spec["code"] != {name: file_sha256(ROOT / name) for name in CODE}:
        raise ValueError("Evaluation code changed after preparation")
    return spec, holdout, old, new, baseline


def states_for(workspace):
    return [(workspace / "holdout-state", workspace / "holdout-state/data/processed/tenderai.sqlite"),
            (workspace / "old-state", workspace / "old-state/db.sqlite"),
            (workspace / "new-state", workspace / "new-state/data/processed/tenderai.sqlite")]


def search_question(searcher, question):
    return searcher.search(question["question"], k=5, strategy="fixed", hybrid=True,
                           parent=True, rerank=False, focus=True,
                           procedure_ids=[question["procedure"]])


def hit_ids(hits):
    return [{"document_id": h["document_id"], "page": int(h["page"])} for h in hits]


def verify_routes(workspace):
    """Check actual retrieval and cached baseline alignment on CPU before GPU use."""
    spec, holdout, old, new, cached = check_prepared(workspace)
    searchers = open_search(states_for(workspace), Path(spec["embed"]))
    routes = {}
    for searcher, questions in zip(searchers, (holdout, old, new)):
        for q in questions:
            hits = search_question(searcher, q)
            if not hits or any(h["document_id"] != q["sha256"] for h in hits):
                raise ValueError("Missing or cross-source retrieval: " + q["id"])
            actual = hit_ids(hits)
            if q["id"] in cached:
                prior = cached[q["id"]]
                if prior.get("retrieved") is not None:
                    if prior["retrieved"] != actual:
                        raise ValueError("Cached retrieval changed: " + q["id"])
                elif prior["retrieved_pages"] != [h["page"] for h in actual]:
                    raise ValueError("Legacy page order changed: " + q["id"])
            routes[q["id"]] = actual
    write(workspace / "routing.json", {"prepared_sha256": file_sha256(workspace / "prepared.json"),
                                      "routes": routes})


def worker(workspace, base, adapter):
    if os.environ.get("TENDERAI_V10_MONITORED") != "1":
        raise ValueError("Monitored inference authorization required")
    spec, holdout, old, new, cached = check_prepared(workspace)
    routing = read(workspace / "routing.json")
    if routing["prepared_sha256"] != file_sha256(workspace / "prepared.json"):
        raise ValueError("CPU routing preflight does not match prepared inputs")
    if set(routing["routes"]) != {q["id"] for q in holdout + old + new}:
        raise ValueError("Incomplete CPU routing preflight")
    results = workspace / "results"
    if results.exists():
        raise ValueError("Results already exist")
    from finetune.qa_v10_inference import load_v10
    hold_search, old_search, new_search = open_search(states_for(workspace), Path(spec["embed"]))
    base_view, tuned_view = load_v10(base, adapter)
    results.mkdir()
    started = time.monotonic()

    def retrieval(searcher):
        def retrieve(q):
            hits = search_question(searcher, q)
            if hit_ids(hits) != routing["routes"][q["id"]]:
                raise ValueError("Retrieval changed after CPU preflight: " + q["id"])
            return hits
        return retrieve

    for label, questions, retrieve, cache, control in (
        ("holdout", holdout, retrieval(hold_search), None, True),
        ("regression_old", old, retrieval(old_search), cached, False),
        ("regression_new", new, retrieval(new_search), cached, False),
    ):
        with (results / (label + ".jsonl")).open("x", encoding="utf-8", buffering=1) as stream:
            for row in iter_evaluation(questions, retrieve, base_view.model, tuned_view, base_view,
                                       cached_baselines=cache, include_base_direct=control):
                stream.write(json.dumps(row, ensure_ascii=False) + "\n")
                stream.flush()
        print(label + " complete", flush=True)
    write(results / "run.json", {"seconds": round(time.monotonic() - started, 3),
                               "prepared_sha256": file_sha256(workspace / "prepared.json"),
                               "routing_sha256": file_sha256(workspace / "routing.json"),
                               "adapter_sha256": file_sha256(adapter / "adapter_model.safetensors"),
                               "outputs": {name: file_sha256(results / name) for name in
                                           ("holdout.jsonl", "regression_old.jsonl", "regression_new.jsonl")}})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("prepare", "verify", "run", "worker"))
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--local", type=Path, default=Path(os.environ.get("LOCALAPPDATA", ".")))
    parser.add_argument("--training-data", type=Path)
    parser.add_argument("--embed", type=Path)
    parser.add_argument("--base", type=Path)
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--authorize-inference", action="store_true")
    args = parser.parse_args()
    offline()
    workspace = args.workspace.resolve()
    if args.mode == "prepare":
        if not args.training_data or not args.embed:
            parser.error("Preparation requires --training-data and --embed")
        prepare(workspace, args.local, args.training_data, args.embed)
        return 0
    if args.mode == "verify":
        verify_routes(workspace)
        return 0
    if not args.authorize_inference or not args.base or not args.adapter:
        parser.error("Inference requires --authorize-inference, --base and --adapter")
    if args.mode == "worker":
        worker(workspace, args.base, args.adapter)
        return 0
    check_prepared(workspace)
    if (workspace / "results").exists() or (workspace / "inference.monitor.jsonl").exists():
        parser.error("Inference outputs must be new")
    from scripts import monitor_gpu_job as monitor
    os.environ["TENDERAI_V10_MONITORED"] = "1"
    command = [sys.executable, str(Path(__file__).resolve()), "worker",
               "--workspace", str(workspace), "--base", str(args.base.resolve()),
               "--adapter", str(args.adapter.resolve()), "--authorize-inference"]
    sys.argv = ["monitor", "--duration-minutes", "60", "--log",
                str(workspace / "inference.monitor.jsonl"), "--disk", str(workspace), "--", *command]
    return monitor.main()


if __name__ == "__main__":
    raise SystemExit(main())
