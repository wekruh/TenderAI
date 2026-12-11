"""Scores for requirement extraction: predicted JSON vs reference JSON.

Per example:
* json_valid     - output parsed to a JSON object
* schema_valid   - object follows finetune.schema (keys, enums, fields, value kinds)
* type/scope/mandatory accuracy
* null_correct   - predicted "no checkable condition" iff the reference says so
* atoms          - each comparison becomes (field, op, value, attributes); micro precision/recall/F1
* core           - same, but only (field, operator, value): the condition is right even if a qualifier is missing
* fields         - only the field names (did it find the right things?)
* logic_correct  - top-level structure (and/or/single/null) matches
* exact          - whole object equal after canonicalisation (arg order ignored)
"""
import json
from collections import Counter

from finetune.schema import parse_output, validate_target


def _norm_value(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return float(v)
    return ' '.join(str(v).lower().replace('iso/iec', 'iso').split())


def atoms(expr):
    """Flatten an expression into comparable condition tuples (negation kept as a flag)."""
    out = []

    def walk(e, negated=False):
        if not isinstance(e, dict):
            return
        op = e.get('op')
        if op in ('and', 'or'):
            for a in e.get('args') or []:
                walk(a, negated)
        elif op == 'not':
            walk(e.get('arg'), not negated)
        else:
            attrs = tuple(sorted((k, _norm_value(v)) for k, v in e.items() if k not in ('op', 'field', 'value')))
            out.append((negated, e.get('field'), op, _norm_value(e.get('value')), attrs))
    walk(expr)
    return out


def logic_shape(expr):
    if expr is None:
        return 'null'
    if not isinstance(expr, dict):
        return 'invalid'
    op = expr.get('op')
    if op in ('and', 'or'):
        return op + '(' + ','.join(sorted(logic_shape(a) for a in expr.get('args') or [])) + ')'
    if op == 'not':
        return 'not(' + logic_shape(expr.get('arg')) + ')'
    return 'cond'


def canonical(obj):
    def canon(e):
        if isinstance(e, dict):
            e = {k: canon(v) for k, v in e.items()}
            if e.get('op') in ('and', 'or') and isinstance(e.get('args'), list):
                e['args'] = sorted(e['args'], key=lambda a: json.dumps(a, sort_keys=True))
            if 'value' in e:
                e['value'] = _norm_value(e['value'])
            return e
        if isinstance(e, list):
            return [canon(x) for x in e]
        return e
    return json.dumps(canon(obj), sort_keys=True)


def score_one(prediction_text, reference):
    pred = parse_output(prediction_text) if isinstance(prediction_text, str) else prediction_text
    if pred is None or not isinstance(pred, dict):
        return {
            'json_valid': False, 'schema_valid': False,
            'type': False, 'scope': False, 'mandatory': False,
            'null_correct': False, 'logic_correct': False,
            'atom_tp': 0, 'atom_pred': 0, 'atom_ref': len(atoms(reference.get('expression'))),
            'core_tp': 0, 'core_pred': 0, 'core_ref': len(atoms(reference.get('expression'))),
            'field_tp': 0, 'field_pred': 0, 'field_ref': len(atoms(reference.get('expression'))),
            'exact': False,
        }
    result = {'json_valid': pred is not None}
    result['schema_valid'] = result['json_valid'] and not validate_target(pred)
    for key in ('type', 'scope', 'mandatory'):
        result[key] = pred.get(key) == reference[key]
    p_expr, r_expr = pred.get('expression'), reference['expression']
    result['null_correct'] = (p_expr is None) == (r_expr is None)
    result['logic_correct'] = logic_shape(p_expr) == logic_shape(r_expr)
    pa, ra = Counter(atoms(p_expr)), Counter(atoms(r_expr))
    result['atom_tp'] = sum((pa & ra).values())
    result['atom_pred'] = sum(pa.values())
    result['atom_ref'] = sum(ra.values())
    pc, rc = Counter(a[:4] for a in pa.elements()), Counter(a[:4] for a in ra.elements())
    result['core_tp'] = sum((pc & rc).values())
    result['core_pred'] = sum(pc.values())
    result['core_ref'] = sum(rc.values())
    pf, rf = Counter(a[1] for a in pa.elements()), Counter(a[1] for a in ra.elements())
    result['field_tp'] = sum((pf & rf).values())
    result['field_pred'] = sum(pf.values())
    result['field_ref'] = sum(rf.values())
    result['exact'] = result['json_valid'] and canonical(pred) == canonical(reference)
    return result


def _prf(tp, pred, ref):
    p = tp / pred if pred else (1.0 if not ref else 0.0)
    r = tp / ref if ref else (1.0 if not pred else 0.0)
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def aggregate(scores):
    n = len(scores)
    if not n:
        return {'n': 0}
    out = {'n': n}
    for key in ('json_valid', 'schema_valid', 'type', 'scope', 'mandatory', 'null_correct', 'logic_correct', 'exact'):
        out[key] = round(sum(s[key] for s in scores) / n, 4)
    for name in ('atom', 'core', 'field'):
        p, r, f = _prf(sum(s[f'{name}_tp'] for s in scores), sum(s[f'{name}_pred'] for s in scores), sum(s[f'{name}_ref'] for s in scores))
        out[f'{name}_precision'], out[f'{name}_recall'], out[f'{name}_f1'] = round(p, 4), round(r, 4), round(f, 4)
    return out
