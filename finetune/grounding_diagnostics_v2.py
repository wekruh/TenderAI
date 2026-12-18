"""Additive per-condition diagnostics. Never alters or approves an F output."""
import re

from .grounding_v2 import ANCHORS, PREFIX, atom_evidence, clauses
from .schema import parse_output, validate_target


def diagnostic_atom_evidence(expr, text):
    """Handle a sentence-final period after a number without changing quotations."""
    matches = []
    for clause in clauses(text):
        normalized = clause[:-1] if re.search(r'\d\.$', clause) else clause
        if atom_evidence(expr, normalized):
            matches.append(clause)
    return matches[0] if len(set(matches)) == 1 else None


def inspect_conditions(raw, text):
    target = parse_output(raw) if isinstance(raw, str) else raw
    if validate_target(target):
        return {'status': 'invalid_candidate', 'conditions': []}
    if target['expression'] is None:
        return {'status': 'candidate_null', 'conditions': []}
    conditions = []
    def walk(expr, path, context):
        op = expr['op']
        if op in ('and', 'or'):
            for i, child in enumerate(expr['args']):
                walk(child, f'{path}.args[{i}]', context + [op])
        elif op == 'not':
            walk(expr['arg'], path + '.arg', context + ['not'])
        else:
            # A matched atom inside a negation or alternative is only lexical
            # evidence. It does not verify its enclosing logic or scope.
            span = diagnostic_atom_evidence(expr, text)
            reason = ('literal_numeric_match' if span else 'field_not_supported' if expr['field'] not in ANCHORS
                      else 'operator_or_value_not_supported' if op not in PREFIX
                      else 'no_unambiguous_literal_match')
            conditions.append({'path': path, 'field': expr['field'], 'logic_context': context,
                               'lexical_status': 'matched' if span else 'unknown', 'reason': reason, 'quote': span})
    walk(target['expression'], 'expression', [])
    return {'status': 'inspected', 'conditions': conditions}
