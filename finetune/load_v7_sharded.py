"""Load a verified derived Qwen3 snapshot for a monitored inference smoke."""
import argparse
from pathlib import Path

from .model_v7_snapshot import REVISION, SNAPSHOT_HASHES
from .reshard_v7 import verify_derived


def verify_v7_derived(path):
    manifest = verify_derived(path)
    if (path.name != REVISION or manifest.get('source_revision') != REVISION
            or manifest.get('source_index_sha256') != SNAPSHOT_HASHES['model.safetensors.index.json']
            or manifest.get('exact_tensor_comparison') is not True):
        raise ValueError('Expected a tensor-verified pinned Qwen3 derived snapshot')
    return manifest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', type=Path, required=True)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--prompt', default='Reply with the word ready.')
    args = p.parse_args()
    verify_v7_derived(args.model)
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    from peft import PeftModel
    if not torch.cuda.is_available():
        p.error('CUDA required')
    tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True)
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                               bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(
        args.model, local_files_only=True, quantization_config=quant, device_map={'': 0})
    model = PeftModel.from_pretrained(model, args.adapter, local_files_only=True).eval()
    prompt = tok.apply_chat_template([{'role': 'user', 'content': args.prompt}],
                                     tokenize=False, add_generation_prompt=True, enable_thinking=False)
    inputs = tok(prompt, return_tensors='pt', add_special_tokens=False).to('cuda')
    with torch.inference_mode():
        output = model.generate(**inputs, max_new_tokens=32, do_sample=False, pad_token_id=tok.eos_token_id)
    print(tok.decode(output[0, inputs['input_ids'].shape[-1]:], skip_special_tokens=True))


if __name__ == '__main__':
    main()
