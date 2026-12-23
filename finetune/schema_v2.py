"""Opt-in extraction schema. No conversion constitutes review or approval."""
from copy import deepcopy
import math

from finetune import schema as v1

# Qualifiers remain explicit; missing keys mean unknown, never unrestricted.
QUALIFIERS = {
    'currency': str, 'window_years': (int, float), 'domain': str,
    'role': str, 'language': str, 'equivalent_accepted': bool,
    'insurance_type': str, 'min_contract_value': (int, float),
    'leading_role': bool, 'priority': str, 'criterion': str,
    'geography': str, 'lot': str, 'period': str, 'period_basis': str,
    'per_period': bool, 'obligation': str, 'expertise': str,
}
SOURCE_KEYS = {'id', 'source', 'procedure', 'lot', 'version', 'page', 'quote'}
ENVELOPE = {'version', 'type', 'scope', 'mandatory', 'status', 'expression', 'provenance'}


def validate_target_v2(obj):
    errors = []
    if not isinstance(obj, dict):
        return ['target must be an object']
    if set(obj) != ENVELOPE:
        errors.append('target keys do not match V2')
    if type(obj.get('version')) is not int or obj['version'] != 2:
        errors.append('version must be 2')
    for key, allowed in [('type', v1.TYPES), ('scope', v1.SCOPES), ('mandatory', v1.MANDATORY),
                         ('status', ('supported', 'unknown', 'unsupported'))]:
        if obj.get(key) not in allowed:
            errors.append(f'invalid {key}')
    sources = obj.get('provenance')
    ids = set()
    if not isinstance(sources, list):
        errors.append('provenance must be a list')
        sources = []
    for s in sources:
        if not isinstance(s, dict) or set(s) != SOURCE_KEYS:
            errors.append('invalid provenance keys')
            continue
        if not isinstance(s['id'], str) or not s['id'] or s['id'] in ids:
            errors.append('invalid or duplicate provenance id')
            continue
        ids.add(s['id'])
        if not isinstance(s['source'], str) or not s['source']:
            errors.append('source required')
        for key in ('procedure', 'lot', 'version', 'quote'):
            if s[key] is not None and (not isinstance(s[key], str) or not s[key]):
                errors.append(f'invalid source {key}')
        if s['page'] is not None and (type(s['page']) is not int or s['page'] < 1):
            errors.append('invalid source page')

    def visit(e, path, depth=0):
        if depth > 32 or not isinstance(e, dict):
            errors.append(f'{path}: invalid expression')
            return
        op = e.get('op')
        if op in ('and', 'or'):
            if set(e) != {'op', 'args'} or not isinstance(e.get('args'), list) or len(e['args']) < 2:
                errors.append(f'{path}: invalid {op}')
                return
            for i, child in enumerate(e['args']):
                visit(child, f'{path}.args[{i}]', depth + 1)
        elif op in ('not', 'if', 'exception'):
            required = {'not': {'op', 'arg'}, 'if': {'op', 'condition', 'then'},
                        'exception': {'op', 'rule', 'unless'}}[op]
            allowed = required | ({'else'} if op == 'if' else set())
            if not required <= set(e) or not set(e) <= allowed:
                errors.append(f'{path}: invalid {op} keys')
                return
            for key in sorted(set(e) - {'op'}):
                visit(e[key], f'{path}.{key}', depth + 1)
        elif op in v1.COMPARE_OPS:
            if set(e) != {'op', 'field', 'value', 'qualifiers', 'evidence'}:
                errors.append(f'{path}: invalid atom keys')
            field = e.get('field')
            if not isinstance(field, str) or not field:
                errors.append(f'{path}: invalid field')
            # Unknown fields must be represented as unsupported, never silently accepted.
            elif field not in v1.FIELDS:
                errors.append(f'{path}: unknown field {field}')
            else:
                kind = v1.FIELDS[field][0]
                val = e.get('value')
                if ((kind == 'number' and (type(val) not in (int, float) or not math.isfinite(val)))
                    or (kind == 'bool' and type(val) is not bool)
                    or (kind == 'text' and (not isinstance(val, str) or not val))):
                    errors.append(f'{path}: invalid value')
            q = e.get('qualifiers')
            if not isinstance(q, dict):
                errors.append(f'{path}: qualifiers must be an object')
            else:
                for key, val in q.items():
                    kind = QUALIFIERS.get(key)
                    if kind is None or not isinstance(val, kind) or (isinstance(val, bool) and kind != bool):
                        errors.append(f'{path}: invalid qualifier {key}')
                    elif isinstance(val, str) and not val.strip():
                        errors.append(f'{path}: empty qualifier {key}')
                    elif type(val) in (int, float) and (not math.isfinite(val) or val < 0):
                        errors.append(f'{path}: invalid numeric qualifier {key}')
            evidence = e.get('evidence')
            if (not isinstance(evidence, list) or any(not isinstance(x, str) or x not in ids for x in evidence)
                    or len(set(evidence)) != len(evidence)):
                errors.append(f'{path}: invalid evidence references')
        else:
            errors.append(f'{path}: unknown operator')

    expr = obj.get('expression')
    if obj.get('status') == 'supported':
        visit(expr, 'expression')
    elif expr is not None:
        errors.append('unknown or unsupported targets must have null expression')
    return errors


def _upgrade(e):
    op = e['op']
    if op in ('and', 'or'):
        if set(e) != {'op', 'args'}:
            raise ValueError('V1 expression has extra keys')
        return {'op': op, 'args': [_upgrade(a) for a in e['args']]}
    if op == 'not':
        if set(e) != {'op', 'arg'}:
            raise ValueError('V1 expression has extra keys')
        return {'op': op, 'arg': _upgrade(e['arg'])}
    return {'op': op, 'field': e['field'], 'value': deepcopy(e['value']),
            'qualifiers': {k: deepcopy(v) for k, v in e.items() if k not in ('op', 'field', 'value')},
            'evidence': []}


def from_v1(obj, provenance=None):
    """Convert valid V1. External provenance is preserved and prevents lossy downgrade."""
    errors = v1.validate_target(obj)
    if errors:
        raise ValueError(errors)
    expr = obj['expression']
    result = {'version': 2, 'type': obj['type'], 'scope': obj['scope'], 'mandatory': obj['mandatory'],
              'status': 'unknown' if expr is None else 'supported',
              'expression': None if expr is None else _upgrade(expr),
              'provenance': deepcopy(provenance) if provenance is not None else []}
    errors = validate_target_v2(result)
    if errors:
        raise ValueError(errors)
    return result


def to_v1(obj):
    """Downgrade only when all V2 information survives the round trip."""
    errors = validate_target_v2(obj)
    if errors:
        raise ValueError(errors)
    if obj['provenance'] or obj['status'] == 'unsupported':
        raise ValueError('V1 cannot represent provenance or unsupported status')

    def down(e):
        op = e['op']
        if op in ('and', 'or'):
            return {'op': op, 'args': [down(a) for a in e['args']]}
        if op == 'not':
            return {'op': op, 'arg': down(e['arg'])}
        if op in ('if', 'exception') or e['evidence']:
            raise ValueError('V1 cannot represent this expression')
        return {'op': op, 'field': e['field'], 'value': deepcopy(e['value']), **deepcopy(e['qualifiers'])}

    result = {k: obj[k] for k in ('type', 'scope', 'mandatory')}
    result['expression'] = None if obj['expression'] is None else down(obj['expression'])
    if v1.validate_target(result) or from_v1(result) != obj:
        raise ValueError('V1 conversion would lose information')
    return result
