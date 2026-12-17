"""Evaluate the pinned Qwen 3B base and V5 adapter on reviewed development excerpts.

Uses local files only. V3/V4 use a different base and must be compared through
saved predictions with compare_real_extraction.py.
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
from finetune.metrics import aggregate, score_one
from scripts.compare_real_extraction import DEFAULT_DATA, load_references, read_rows

REVISION = "aa8e72537993ba99e69dfaafa59ed015b17504d1"
BASE_ID = "Qwen/Qwen2.5-3B-Instruct"


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path", type=Path, required=True)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--adapter", type=Path)
    selection.add_argument("--base-only", action="store_true", help="Evaluate the pinned base alone")
    parser.add_argument("--adapter-only", action="store_true", help="Skip base when its matched run already exists")
    parser.add_argument("--device", choices=["mps", "cpu", "cuda"], default="mps")
    parser.add_argument("--four-bit", action="store_true", help="Use CUDA NF4 quantization as in training")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, required=True, help="New output directory")
    parser.add_argument("--limit", type=int, help="Plumbing smoke test only")
    args = parser.parse_args()
    if args.adapter_only and args.base_only:
        parser.error("--adapter-only requires --adapter")
    if args.four_bit and args.device != "cuda":
        parser.error("--four-bit requires --device cuda")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be positive")
    if not args.model_path.is_dir() or args.model_path.resolve().name != REVISION:
        parser.error("Expected the pinned local 3B snapshot")
    if args.adapter:
        weights = args.adapter / "adapter_model.safetensors"
        config = args.adapter / "adapter_config.json"
        if not weights.is_file() or not config.is_file():
            parser.error("Adapter weights and configuration required")
        declared_base = json.loads(config.read_text(encoding="utf-8")).get("base_model_name_or_path")
        if declared_base != BASE_ID and (not declared_base or Path(declared_base).resolve() != args.model_path.resolve()):
            parser.error("Adapter must declare the pinned 3B model family")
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
    torch.set_num_threads(4)
    torch.manual_seed(42)
    dtype = torch.float32 if args.device == "cpu" else torch.float16
    settings = {
        "role": "smoke_only" if args.limit else "development_comparison",
        "model_id": BASE_ID, "model_revision": REVISION,
        "device": args.device, "dtype": str(dtype), "torch": str(torch.__version__),
        "decoding": "greedy", "max_new_tokens": 320, "seed": 42,
        "data_sha256": digest(args.data), "limit": args.limit,
        "quantization": "4-bit NF4 double quantization" if args.four_bit else "none",
    }
    if args.adapter:
        settings.update(adapter_config_sha256=digest(config), adapter_weights_sha256=digest(weights))
    (args.out / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    tok = AutoTokenizer.from_pretrained(str(args.model_path), local_files_only=True)
    if args.four_bit:
        from transformers import BitsAndBytesConfig
        quantization = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                         bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=dtype)
        base = AutoModelForCausalLM.from_pretrained(
            str(args.model_path), quantization_config=quantization, device_map={"": 0}, local_files_only=True
        )
    else:
        base = AutoModelForCausalLM.from_pretrained(
            str(args.model_path), torch_dtype=dtype, local_files_only=True
        ).to(args.device)
    model = PeftModel.from_pretrained(base, str(args.adapter), local_files_only=True) if args.adapter else base
    model.eval()
    if args.device == "cuda":
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
    scores = ({"v5": []} if args.adapter_only else {"base": [], "v5": []}) if args.adapter else {"base": []}
    with (args.out / "predictions.jsonl").open("w", encoding="utf-8") as stream:
        for index, row in enumerate(rows):
            meta = row["metadata"]
            ref = refs[meta["id"]]["reference"]
            prompt = tok.apply_chat_template(row["messages"][:-1], tokenize=False, add_generation_prompt=True)
            enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to(args.device)
            for label in scores:
                ctx = model.disable_adapter() if label == "base" and args.adapter else nullcontext()
                start = time.monotonic()
                with torch.inference_mode(), ctx:
                    generated = model.generate(**enc, max_new_tokens=320, do_sample=False,
                                               pad_token_id=tok.eos_token_id)
                if args.device == "cuda":
                    torch.cuda.synchronize()
                raw = tok.decode(generated[0, enc["input_ids"].shape[1]:], skip_special_tokens=True)
                score = score_one(raw, ref)
                scores[label].append(score)
                result = {"index": index, **{k: meta[k] for k in ("id", "procedure", "document", "page")},
                          "model": label, "reference": ref, "raw_output": raw, "score": score,
                          "seconds": round(time.monotonic() - start, 3)}
                stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                stream.flush()
            print(f"{index + 1}/{len(rows)}", flush=True)
    (args.out / "metrics.json").write_text(json.dumps(
        {label: aggregate(values) for label, values in scores.items()}, indent=2), encoding="utf-8")
    if args.device == "cuda":
        (args.out / "memory.json").write_text(json.dumps({
            "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        }, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
