"""Requirement extraction with the fine-tuned adapter (FT-003), plus the bridge to the decision engine.

The model only *suggests* a structured requirement. The output is schema-checked,
shown to the user, and eligibility is decided by the deterministic engine from
company facts the user provides. Missing facts stay ``unknown``.

Heavy dependencies (torch, transformers, peft) are imported lazily so the rest of
the app and the tests run without them. Install with ``pip install -r requirements-model.txt``.
"""
import copy
import json
import os
import pathlib
import time

from finetune.schema import FIELDS, messages, parse_output, validate_target

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_BASE = 'Qwen/Qwen2.5-1.5B-Instruct'
DEFAULT_ADAPTER = os.environ.get('TENDERAI_ADAPTER', str(ROOT / 'models/tenderai-adapter'))

# Qualifiers that change what a fact means (a project manager's experience is a
# different fact from a developer's). They become part of the fact key.
KEY_QUALIFIERS = ('role', 'language', 'domain', 'window_years', 'priority', 'insurance_type', 'criterion')
# Qualifiers the engine checks directly against the fact.
ENGINE_QUALIFIERS = ('currency',)


class RequirementExtractor:
    def __init__(self, base_model=DEFAULT_BASE, adapter=DEFAULT_ADAPTER, device=None, max_new_tokens=320):
        self.base_model, self.adapter, self.max_new_tokens = base_model, adapter, max_new_tokens
        self.device = device
        self._tok = self._model = None
        self.has_adapter = False

    def load(self):
        if self._model is not None:
            return self
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        device = self.device or ('cuda' if torch.cuda.is_available() else 'cpu')
        dtype = torch.float16 if device == 'cuda' else torch.float32
        self._tok = AutoTokenizer.from_pretrained(self.base_model)
        model = AutoModelForCausalLM.from_pretrained(self.base_model, torch_dtype=dtype).to(device)
        if self.adapter and pathlib.Path(self.adapter, 'adapter_config.json').exists():
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, self.adapter)
            self.has_adapter = True
        model.eval()
        self._model, self.device = model, device
        return self

    def _generate(self, excerpt):
        import torch
        prompt = self._tok.apply_chat_template(messages(excerpt), tokenize=False, add_generation_prompt=True)
        enc = self._tok(prompt, return_tensors='pt', add_special_tokens=False).to(self.device)
        with torch.no_grad():
            out = self._model.generate(input_ids=enc['input_ids'], attention_mask=enc['attention_mask'],
                                       max_new_tokens=self.max_new_tokens, do_sample=False, temperature=None,
                                       top_p=None, top_k=None, pad_token_id=self._tok.pad_token_id or self._tok.eos_token_id)
        return self._tok.decode(out[0][enc['input_ids'].shape[1]:], skip_special_tokens=True)

    def extract(self, excerpt, use_adapter=True):
        """Return {'raw', 'parsed', 'errors', 'seconds', 'model'} for one excerpt."""
        self.load()
        start = time.time()
        if use_adapter or not self.has_adapter:
            raw = self._generate(excerpt)
            label = 'fine-tuned' if self.has_adapter else 'base (no adapter found)'
        else:
            with self._model.disable_adapter():
                raw = self._generate(excerpt)
            label = 'base'
        parsed = parse_output(raw)
        errors = validate_target(parsed) if parsed is not None else ['output is not a JSON object']
        return {'raw': raw, 'parsed': parsed, 'errors': errors, 'seconds': round(time.time() - start, 2), 'model': label}


def fact_key(condition):
    """Stable key for the company fact a condition needs, e.g. experience_years[role=data_engineer]."""
    quals = [f'{k}={condition[k]}' for k in KEY_QUALIFIERS if condition.get(k) not in (None, '')]
    return condition['field'] + (f'[{",".join(quals)}]' if quals else '')


def conditions(expr):
    if not isinstance(expr, dict):
        return []
    if expr.get('op') in ('and', 'or'):
        return [c for a in expr.get('args') or [] for c in conditions(a)]
    if expr.get('op') == 'not':
        return conditions(expr.get('arg'))
    return [expr]


def required_facts(expr):
    """Facts needed to evaluate an extracted expression: [{key, field, kind, currency}], de-duplicated."""
    seen, out = set(), []
    for c in conditions(expr):
        key = fact_key(c)
        if key in seen or c.get('field') not in FIELDS:
            continue
        seen.add(key)
        kind = FIELDS[c['field']][0]
        if c.get('op') == 'contains':
            kind = 'list'
        out.append({'key': key, 'field': c['field'], 'kind': kind, 'currency': c.get('currency')})
    return out


def to_engine(expr):
    """Translate an extracted expression into the decision-engine grammar (fields become fact keys)."""
    if not isinstance(expr, dict):
        return None
    if expr.get('op') in ('and', 'or'):
        return {'op': expr['op'], 'args': [to_engine(a) for a in expr.get('args') or []]}
    if expr.get('op') == 'not':
        return {'op': 'not', 'arg': to_engine(expr.get('arg'))}
    out = {'op': expr['op'], 'field': fact_key(expr), 'value': expr.get('value')}
    for k in ENGINE_QUALIFIERS:
        if expr.get(k) is not None:
            out[k] = expr[k]
    return out


def assess_extracted(parsed, facts, source):
    """Run the engine on a model suggestion. Always provisional; never human-verified."""
    from core.decision_engine.validated import assess_requirement
    if not parsed or validate_target(parsed):
        return {'status': 'unknown', 'provisional': True, 'reason': 'model output failed schema validation'}
    if parsed.get('expression') is None:
        return {'status': 'unknown', 'provisional': True, 'reason': 'no checkable condition in the excerpt'}
    if '"op": "not"' in json.dumps(parsed['expression']):
        return {'status': 'unknown', 'provisional': True, 'reason': 'negated conditions are not supported by the engine'}
    requirement = {**source, 'expression': to_engine(copy.deepcopy(parsed['expression'])), 'verification_status': 'machine_extracted'}
    return assess_requirement(requirement, facts)
