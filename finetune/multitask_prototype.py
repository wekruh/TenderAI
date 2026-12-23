"""Deterministic candidate tasks from the V5 synthetic training split only."""
from copy import deepcopy
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from pathlib import Path

from .schema import validate_target
from .schema_v2 import from_v1, validate_target_v2

TRAIN = Path(__file__).resolve().parents[1] / 'data/finetune/v4/train.jsonl'
TRAIN_SHA256 = '78a55932683f184b39302ad9024afbb86f82312f597ad3aebf9627b5888a9100'
NUMBER = re.compile(r'(?<![\w.,])\d+(?:,\d{3})*(?:\.\d+)?(?!\w|[.,]\d)')


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def literal_anchor(text, value):
    """Return a unique literal value span, or abstain. This is not entailment."""
    matches = []
    if type(value) in (int, float):
        for m in NUMBER.finditer(text):
            try:
                if Decimal(m.group().replace(',', '')) == Decimal(str(value)):
                    matches.append((m.start(), m.end()))
            except InvalidOperation:
                continue
    elif isinstance(value, str) and value:
        matches = [(m.start(), m.end()) for m in re.finditer(re.escape(value), text)]
    return matches[0] if len(matches) == 1 else None


def atoms(expr):
    if expr['op'] in ('and', 'or'):
        for child in expr['args']:
            yield from atoms(child)
    elif expr['op'] == 'not':
        yield from atoms(expr['arg'])
    else:
        yield expr


def source_record(sid, quote):
    return {'id': sid, 'source': 'v5-synthetic-train', 'procedure': None,
            'lot': None, 'version': None, 'page': None, 'quote': quote}


def generate_row(row):
    """Generate candidate tasks; labels inherit synthetic V1 annotations only."""
    if row.get('metadata', {}).get('origin') not in ('synthetic_template', 'synthetic_handwritten'):
        raise ValueError('only synthetic training rows are supported')
    messages = row['messages']
    if [m['role'] for m in messages] != ['system', 'user', 'assistant']:
        raise ValueError('unexpected message layout')
    text = messages[1]['content']
    if not text.startswith('Excerpt:\n'):
        # Archived files may retain CRLF within the JSON string.
        if not text.startswith('Excerpt:\r\n'):
            raise ValueError('missing excerpt prefix')
        text = text[len('Excerpt:\r\n'):]
    else:
        text = text[len('Excerpt:\n'):]
    target = json.loads(messages[2]['content'])
    errors = validate_target(target)
    if errors:
        raise ValueError(errors)
    row_id = digest(text + '\n' + json.dumps(target, sort_keys=True, ensure_ascii=False))

    def task(kind, output):
        return {'source_id': row_id, 'origin': 'synthetic_train', 'task': kind,
                'text': text, 'output': output, 'training_approved': False}

    result = [task('classification', {k: target[k] for k in ('type', 'scope', 'mandatory')})]
    if target['expression'] is None:
        return result
    original_atoms = list(atoms(target['expression']))
    anchors = []
    for a in original_atoms:
        span = literal_anchor(text, a['value'])
        anchors.append(span)
        if span is not None:
            start, end = span
            result.append(task('value_span', {'field': a['field'], 'start': start,
                                               'end': end, 'quote': text[start:end]}))
            result.append(task('atom', {'condition': deepcopy(a),
                                        'value_anchor': {'start': start, 'end': end, 'quote': text[start:end]}}))
    if all(span is not None for span in anchors):
        v2 = from_v1(target)
        v2['provenance'] = [source_record('context', text)]
        for i, (a, span) in enumerate(zip(atoms(v2['expression']), anchors)):
            start, end = span
            sid = f'value-{i}'
            v2['provenance'].append(source_record(sid, text[start:end]))
            a['evidence'] = ['context', sid]
        if validate_target_v2(v2):
            raise ValueError('invalid generated V2')
        result.append(task('composition', v2))
    return result


def generate_training_candidates():
    """No path parameter: evaluation splits cannot be selected by this entry point."""
    data = TRAIN.read_bytes()
    if hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest() != TRAIN_SHA256:
        raise ValueError('frozen training split hash mismatch')
    for line in data.decode('utf-8').splitlines():
        if line.strip():
            yield from generate_row(json.loads(line))
