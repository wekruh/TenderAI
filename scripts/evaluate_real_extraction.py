"""Run matched base, V3 and V4 extraction on the reviewed development corpus.

Requires local model and PEFT adapters. No network downloads are permitted.
"""
import argparse
import hashlib
import json
import sys
import time
from contextlib import nullcontext
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.compare_real_extraction import DEFAULT_DATA, load_references, read_rows
from finetune.metrics import aggregate, score_one


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True, help="Local pinned base snapshot")
    parser.add_argument("--v3", type=Path, required=True)
    parser.add_argument("--v4", type=Path, required=True)
    parser.add_argument("--device", choices=["cpu", "mps", "cuda"], required=True)
    parser.add_argument("--limit", type=int, help="Smoke test only; comparisons require the full set")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if not args.model.is_dir():
        parser.error("Local base snapshot missing")
    for adapter in (args.v3, args.v4):
        if not all((adapter / name).is_file() for name in ("adapter_config.json", "adapter_model.safetensors")):
            parser.error(f"Missing PEFT adapter files: {adapter}")
    if args.v3.resolve() == args.v4.resolve() and args.limit is None:
        parser.error("Identical adapters are permitted only for smoke testing with --limit")
    refs = load_references(args.data)
    rows = read_rows(args.data)[:args.limit]

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from peft import PeftModel

    if args.device == "mps" and not torch.backends.mps.is_available():
        parser.error("MPS unavailable")
    if args.device == "cuda" and not torch.cuda.is_available():
        parser.error("CUDA unavailable")
    args.out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    dtype = torch.float32 if args.device == "cpu" else torch.float16
    settings = {
        "role": "smoke_only" if args.limit else "development_comparison", "limit": args.limit, "device": args.device, "dtype": str(dtype),
        "decoding": "greedy", "max_new_tokens": 320, "seed": 42,
        "model": str(args.model.resolve()), "torch": torch.__version__,
        "data_sha256": digest(args.data),
        "adapters": {name: {"config_sha256": digest(path / "adapter_config.json"),
                            "weights_sha256": digest(path / "adapter_model.safetensors")}
                     for name, path in (("v3", args.v3), ("v4", args.v4))},
    }
    (args.out / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    tok = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True)
    base = AutoModelForCausalLM.from_pretrained(str(args.model), torch_dtype=dtype, local_files_only=True).to(args.device)
    model = PeftModel.from_pretrained(base, str(args.v3), adapter_name="v3", local_files_only=True)
    model.load_adapter(str(args.v4), adapter_name="v4", local_files_only=True)
    model.eval()
    scores = {label: [] for label in ("base", "v3", "v4")}
    with (args.out / "predictions.jsonl").open("w", encoding="utf-8") as stream:
        for index, row in enumerate(rows):
            meta = row["metadata"]
            ref = refs[meta["id"]]["reference"]
            prompt = tok.apply_chat_template(row["messages"][:-1], tokenize=False, add_generation_prompt=True)
            enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(args.device)
            for label in scores:
                if label == "base":
                    ctx = model.disable_adapter()
                else:
                    model.set_adapter(label)
                    ctx = nullcontext()
                start = time.monotonic()
                with torch.inference_mode(), ctx:
                    generated = model.generate(**enc, max_new_tokens=320, do_sample=False, pad_token_id=tok.eos_token_id)
                raw = tok.decode(generated[0, enc["input_ids"].shape[1]:], skip_special_tokens=True)
                score = score_one(raw, ref)
                scores[label].append(score)
                result = {"index": index, "id": meta["id"], "procedure": meta["procedure"],
                          "document": meta["document"], "page": meta["page"], "model": label,
                          "reference": ref, "raw_output": raw, "score": score,
                          "seconds": round(time.monotonic() - start, 3)}
                stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                stream.flush()
            print(f"{index + 1}/{len(rows)}", flush=True)
    (args.out / "metrics.json").write_text(json.dumps(
        {label: aggregate(values) for label, values in scores.items()}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
