"""Evaluate a local Qwen3-4B base without an incompatible Qwen2 adapter."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.metrics import aggregate, score_one
from finetune.constrained_v5 import SchemaConstraint
from scripts.compare_real_extraction import DEFAULT_DATA, load_references, read_rows
from scripts.run_v5_inference_experiment import IDENTIFY, messages_for, verified_spans, strict_json
from scripts.evaluate_real_extraction_v5 import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.snapshot.resolve().name != args.revision or len(args.revision) != 40:
        parser.error("Expected pinned local snapshot revision")
    refs = load_references(DEFAULT_DATA)
    rows = read_rows(DEFAULT_DATA)
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, LogitsProcessorList
    if not torch.cuda.is_available():
        parser.error("CUDA required")
    args.out.mkdir(parents=True, exist_ok=False)
    torch.manual_seed(42)
    torch.set_num_threads(4)
    tok = AutoTokenizer.from_pretrained(str(args.snapshot), local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                               bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(str(args.snapshot), local_files_only=True,
                                                  quantization_config=quant, device_map={"": 0}).eval()
    constraint = SchemaConstraint(tok, vocab_size=model.config.vocab_size)
    torch.cuda.reset_peak_memory_stats()
    def generate(messages, budget, constrained=False):
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
        enc = tok(prompt, return_tensors="pt", add_special_tokens=False).to("cuda")
        kwargs = {}
        if constrained:
            kwargs["logits_processor"] = LogitsProcessorList([constraint.logits_processor(enc["input_ids"].shape[-1])])
        with torch.inference_mode():
            out = model.generate(**enc, max_new_tokens=budget, do_sample=False, pad_token_id=tok.eos_token_id, **kwargs)
        torch.cuda.synchronize()
        return tok.decode(out[0, enc["input_ids"].shape[-1]:], skip_special_tokens=True)
    settings = {"model": "Qwen/Qwen3-4B", "revision": args.revision, "adapter": None,
                "method": "F", "thinking": False, "quantization": "NF4 double fp16",
                "data_sha256": digest(DEFAULT_DATA), "identify_budget": 160, "extract_budget": 320}
    (args.out / "settings.json").write_text(json.dumps(settings, indent=2), encoding="utf8")
    scores = []
    with (args.out / "predictions.jsonl").open("w", encoding="utf8") as f:
        for row in rows:
            meta = row["metadata"]
            ref = refs[meta["id"]]["reference"]
            start = time.monotonic()
            excerpt = row["messages"][-2]["content"].removeprefix("Excerpt:\n")
            identified = generate([{"role": "system", "content": IDENTIFY},
                                   {"role": "user", "content": excerpt}], 160)
            spans = verified_spans(identified, excerpt)
            raw = generate(messages_for("F", row["messages"][:-1], spans=spans), 320, True)
            score = score_one(raw, ref)
            scores.append(score)
            f.write(json.dumps({"id": meta["id"], "reference": ref, "raw_output": raw,
                                "identify_raw": identified, "verified_spans": spans, "score": score,
                                "strict_json": strict_json(raw), "seconds": time.monotonic()-start},
                               ensure_ascii=False) + "\n")
            f.flush()
            print(meta["id"], flush=True)
    (args.out / "metrics.json").write_text(json.dumps({"scores": aggregate(scores),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved()}, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
