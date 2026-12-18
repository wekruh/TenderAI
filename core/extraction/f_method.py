"""Opt-in two-stage, schema-constrained extraction using a loaded LoRA model."""
import json
import time

from finetune.schema import messages, parse_output, validate_target
from scripts.run_v5_inference_experiment import IDENTIFY, messages_for, verified_spans


def run_two_stage(excerpt, generate):
    """The generator accepts messages, token budget and a constraint flag."""
    raw_spans = generate([{'role': 'system', 'content': IDENTIFY},
                          {'role': 'user', 'content': excerpt}], 160, False)
    spans = verified_spans(raw_spans, excerpt)
    prompt = messages_for('F', messages(excerpt), spans=spans)
    raw = generate(prompt, 320, True)
    parsed = parse_output(raw)
    errors = validate_target(parsed) if parsed is not None else ['output is not a JSON object']
    try:
        if not isinstance(json.loads(raw), dict):
            errors.append('output is not a JSON object')
    except (TypeError, ValueError):
        errors.append('output is not a single complete JSON object')
    return raw, parsed, errors, spans


def extract_f(local_model, excerpt):
    """Use the enabled adapter only. Errors propagate to the UI."""
    local_model.load()
    if not local_model.has_adapter:
        raise RuntimeError('F yöntemi için yüklenmiş bir V5 adaptörü gerekiyor.')
    import torch
    from transformers import LogitsProcessorList
    from finetune.constrained_v5 import SchemaConstraint

    tok, model = local_model.tokenizer, local_model.model
    constraint = SchemaConstraint(tok, vocab_size=model.config.vocab_size)

    def generate(prompt, budget, constrained):
        formatted = tok.apply_chat_template(prompt, tokenize=False, add_generation_prompt=True)
        enc = tok(formatted, return_tensors='pt', add_special_tokens=False).to(local_model.device)
        options = {}
        if constrained:
            options['logits_processor'] = LogitsProcessorList([
                constraint.logits_processor(enc['input_ids'].shape[-1])])
        with torch.inference_mode():
            output = model.generate(**enc, max_new_tokens=budget, do_sample=False,
                                    pad_token_id=tok.eos_token_id, **options)
        return tok.decode(output[0, enc['input_ids'].shape[-1]:], skip_special_tokens=True)

    start = time.monotonic()
    raw, parsed, errors, spans = run_two_stage(excerpt, generate)
    return {'raw': raw, 'parsed': parsed, 'errors': errors, 'verified_spans': spans,
            'seconds': round(time.monotonic() - start, 2), 'model': 'F · experimental'}
