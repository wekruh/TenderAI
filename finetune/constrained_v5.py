"""Schema-constrained, single-sequence HF generation for V5 evaluation.

The grammar fixes key order and permits recursive expressions, null, and
field-specific optional attributes. It cannot establish source support.
Requires xgrammar==0.2.9 and torch.
"""
from .schema import TYPES, SCOPES, MANDATORY, FIELDS, COMPARE_OPS


def extraction_json_schema():
    """Build a JSON Schema using the existing extraction vocabulary."""
    string = {'type': 'string'}
    number = {'type': 'number'}
    boolean = {'type': 'boolean'}
    attribute_types = {
        'window_years': number, 'min_contract_value': number,
        'leading_role': boolean, 'equivalent_accepted': boolean,
    }

    def obj(properties, required=None):
        return {'type': 'object', 'properties': properties,
                'required': list(properties) if required is None else required,
                'additionalProperties': False}

    def enum(values):
        return {'type': 'string', 'enum': list(values)}

    ref = {'$ref': '#/$defs/expression'}
    comparisons = []
    for field, (kind, attrs) in FIELDS.items():
        props = {'op': enum(COMPARE_OPS), 'field': enum([field]),
                 'value': {'number': number, 'text': string, 'bool': boolean}[kind]}
        props.update({a: attribute_types.get(a, string) for a in attrs})
        comparisons.append(obj(props, ['op', 'field', 'value']))
    expr = {'anyOf': [
        *comparisons,
        obj({'op': enum(['and', 'or']),
             'args': {'type': 'array', 'items': ref, 'minItems': 2}}),
        obj({'op': enum(['not']), 'arg': ref}),
    ]}
    root = obj({'type': enum(TYPES), 'scope': enum(SCOPES),
                'mandatory': enum(MANDATORY),
                'expression': {'anyOf': [ref, {'type': 'null'}]}})
    root['$defs'] = {'expression': expr}
    return root


class SchemaConstraint:
    """Compile once per tokenizer and reuse across single-example generations."""

    def __init__(self, tokenizer, vocab_size=None):
        import xgrammar as xgr
        info = xgr.TokenizerInfo.from_huggingface(tokenizer, vocab_size=vocab_size)
        compiler = xgr.GrammarCompiler(info, max_threads=2)
        self.compiled = compiler.compile_json_schema(extraction_json_schema())
        self.vocab_size = info.vocab_size

    def logits_processor(self, prompt_length):
        """Create fresh state for one greedy generate call (batch=1, no beams)."""
        import torch
        import xgrammar as xgr
        from transformers import LogitsProcessor

        compiled, vocab_size = self.compiled, self.vocab_size

        class Processor(LogitsProcessor):
            def __init__(self):
                self.matcher = xgr.GrammarMatcher(compiled)
                self.mask = xgr.allocate_token_bitmask(1, vocab_size)
                self.seen = []

            def __call__(self, input_ids, scores):
                if input_ids.shape[0] != 1 or scores.shape[0] != 1:
                    raise ValueError('Schema constraint supports batch=1 and no beams')
                generated = input_ids[0, prompt_length:].tolist()
                if generated[:len(self.seen)] != self.seen:
                    raise ValueError('Generation changed prefix; create a new processor')
                for token in generated[len(self.seen):]:
                    if not self.matcher.accept_token(token):
                        raise ValueError(f'Grammar rejected generated token {token}')
                self.seen = generated
                self.matcher.fill_next_token_bitmask(self.mask)
                xgr.apply_token_bitmask_inplace(
                    scores, self.mask.to(scores.device), vocab_size=vocab_size,
                    backend='torch_native' if scores.is_cuda else 'cpu')
                return scores

        return Processor()
