"""Conservative source checks for frozen extraction candidates.

Checks establish lexical support for a narrow set of atoms. Unchecked cases
remain unknown. This module never reads references or changes a candidate.
"""
import re
from decimal import Decimal, InvalidOperation

from .schema import parse_output, validate_target
from .schema_v2 import from_v1, validate_target_v2

ANCHORS = {
    'turnover_latest_year': r'\bturnover\b',
    'turnover_average': r'\bturnover\b',
    'specific_turnover_average': r'\bturnover\b',
    'net_equity': r'\b(?:net equity|equity)\b',
    'current_ratio': r'\bcurrent ratio\b',
    'insurance_cover': r'\b(?:insurance|cover|indemnity|liability)\b',
    'similar_projects': r'\b(?:projects|contracts)\b',
    'employees_average': r'\b(?:employees|staff)\b',
    'staff_count': r'\b(?:staff|persons|people|engineers|experts)\b',
    'experience_years': r'\bexperience\b',
    'availability_percent': r'\b(?:availability|uptime)\b',
    'response_time_hours': r'\bresponse\b',
    'resolution_time_hours': r'\b(?:resolution|resolve)\b',
    'delivery_days': r'\b(?:delivery|deliver)\b',
    'warranty_months': r'\bwarranty\b',
    'award_weight_percent': r'\b(?:weight|weighting)\b',
}
PREFIX = {
    'ge': r'(?:at least|no less than|not less than|minimum(?: of)?|equal to or greater than)',
    'gt': r'(?:more than|greater than|above|exceed(?:s|ing)?)',
    'le': r'(?:at most|no more than|not more than|maximum(?: of)?|within|up to)',
    'lt': r'(?:less than|below|under)',
    'eq': r'(?:exactly|equal to)',
}
SUFFIX = {'ge': r'(?:or more|or greater)', 'le': r'(?:or less|or fewer)', 'eq': r'exactly'}
NUMBER = r'(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?(?![\w.])'
FIELD_TYPES = {
    'turnover_latest_year': 'financial_turnover', 'turnover_average': 'financial_turnover',
    'specific_turnover_average': 'financial_turnover', 'current_ratio': 'financial_ratio',
    'net_equity': 'financial_ratio', 'insurance_cover': 'insurance', 'similar_projects': 'past_projects',
    'staff_count': 'team_composition', 'experience_years': 'staff_experience',
    'availability_percent': 'service_level', 'response_time_hours': 'service_level',
    'resolution_time_hours': 'service_level', 'delivery_days': 'technical_specification',
    'warranty_months': 'technical_specification', 'award_weight_percent': 'award_criterion',
}
SCOPE_CUES = {
    'company': r'\b(?:bidder|bidders|tenderer|tenderers|supplier|company|economic operator)\b',
    'staff': r'\b(?:staff|personnel|team|experts|engineers|person)\b',
    'product': r'\b(?:product|system|solution|service)\b',
    'consortium': r'\b(?:consortium|joint venture)\b',
    'contract': r'\b(?:contract|contractor)\b',
}


def clauses(text):
    # Avoid splitting decimal thresholds and common abbreviation punctuation.
    return [s.strip() for s in re.split(r'(?<=[.!?;])\s+(?=[A-Z])|\n+', text) if s.strip()]


def decimal(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        return Decimal(str(value).replace(',', ''))
    except InvalidOperation:
        return None


def atom_evidence(atom, text):
    field, op, value = atom.get('field'), atom.get('op'), decimal(atom.get('value'))
    if field not in ANCHORS or op not in PREFIX or value is None:
        return None
    matches = []
    for clause in clauses(text):
        anchors = list(re.finditer(ANCHORS[field], clause, re.I))
        if not anchors:
            continue
        # Explicit negation or alternatives need semantic review.
        if re.search(r'\b(?:unless|except|not required|not mandatory|either|or equivalent)\b', clause, re.I):
            continue
        for number in re.finditer(NUMBER, clause):
            if decimal(number.group()) != value:
                continue
            if not any(min(abs(a.start() - number.end()), abs(number.start() - a.end())) <= 48 for a in anchors):
                continue
            left, right = clause[:number.start()], clause[number.end():]
            prefix = re.search(r'\b' + PREFIX[op] + r'\s*(?:[A-Z]{3}\s*)?$', left, re.I)
            suffix = SUFFIX.get(op) and re.match(r'\s*' + SUFFIX[op] + r'\b', right, re.I)
            if not (prefix or suffix):
                continue
            # Prevent matching 'less than' inside 'no less than'.
            if op == 'lt' and re.search(r'\b(?:no|not)\s+less than\s*$', left, re.I):
                continue
            if op == 'gt' and re.search(r'\b(?:no|not|or)\s+(?:more|greater) than\s*$', left, re.I):
                continue
            qualifiers = {k: v for k, v in atom.items() if k not in ('field', 'op', 'value')}
            if any(not isinstance(v, (str, int, float)) or isinstance(v, bool)
                   or str(v).casefold() not in clause.casefold() for v in qualifiers.values()):
                continue
            matches.append(clause)
    return matches[0] if len(set(matches)) == 1 else None


def verify_expression(expr, text):
    if not isinstance(expr, dict):
        return None
    op = expr.get('op')
    if op in ('and', 'or'):
        args = expr.get('args', [])
        if len(args) < 2:
            return None
        evidence = [verify_expression(a, text) for a in args]
        # Logic must be explicitly supported in a shared clause.
        if any(e is None for e in evidence):
            return None
        spans = [s for group in evidence for s in group]
        connector = r'\band\b' if op == 'and' else r'\bor\b'
        if len(set(spans)) != 1 or not re.search(connector, spans[0], re.I):
            return None
        if re.search(r'\b(?:unless|except)\b', spans[0], re.I):
            return None
        return list(dict.fromkeys(spans))
    if op == 'not':
        return None
    span = atom_evidence(expr, text)
    return [span] if span else None


def verify_candidate(raw, text):
    """Return source evidence and an explicit unknown on unsupported candidates."""
    target = parse_output(raw) if isinstance(raw, str) else raw
    if validate_target(target):
        return {'status': 'unknown', 'reason': 'invalid_candidate', 'evidence': []}
    if target['expression'] is None:
        return {'status': 'unknown', 'reason': 'null_is_not_proof_of_absence', 'evidence': []}
    def types_match(expr):
        if expr.get('op') in ('and', 'or'):
            return all(types_match(a) for a in expr.get('args', []))
        if expr.get('op') == 'not':
            return False
        return FIELD_TYPES.get(expr.get('field')) == target['type']
    if not types_match(target['expression']):
        return {'status': 'unknown', 'reason': 'unverified_type', 'evidence': []}
    evidence = verify_expression(target['expression'], text)
    if evidence is None:
        return {'status': 'unknown', 'reason': 'unverified_expression', 'evidence': []}
    joined = ' '.join(evidence)
    cue = SCOPE_CUES.get(target['scope'])
    if not cue or not re.search(cue, joined, re.I):
        return {'status': 'unknown', 'reason': 'unverified_scope', 'evidence': []}
    mandatory = target['mandatory']
    if (mandatory == 'mandatory' and not re.search(r'\b(?:must|shall|required|minimum)\b', joined, re.I)
            or mandatory == 'optional' and not re.search(r'\b(?:optional|not mandatory)\b', joined, re.I)
            or mandatory == 'unclear'):
        return {'status': 'unknown', 'reason': 'unverified_obligation', 'evidence': []}
    return {'status': 'supported', 'reason': 'lexical_expression_only', 'evidence': evidence}


def ground_candidate_v2(raw, text, source):
    """Return a V2 envelope plus audit reason. Source metadata is supplied by caller."""
    target = parse_output(raw) if isinstance(raw, str) else raw
    audit = verify_candidate(target, text)
    if validate_target(target):
        return None, audit
    provenance = []
    for i, quote in enumerate(audit['evidence']):
        provenance.append({'id': f's{i}', 'source': source['source'],
                           'procedure': source.get('procedure'), 'lot': source.get('lot'),
                           'version': source.get('version'), 'page': source.get('page'), 'quote': quote})
    envelope = from_v1(target, provenance)
    if audit['status'] != 'supported':
        envelope.update(status='unknown', expression=None)
    else:
        def attach(expr, original):
            if expr['op'] in ('and', 'or'):
                for child, old in zip(expr['args'], original['args']):
                    attach(child, old)
            else:
                quote = atom_evidence(original, text)
                expr['evidence'] = [p['id'] for p in provenance if p['quote'] == quote]
        attach(envelope['expression'], target['expression'])
    if validate_target_v2(envelope):
        raise ValueError('Generated invalid V2 envelope')
    return envelope, audit


def scoring_projection(envelope):
    """Explicitly discard provenance for the legacy metric only, retaining unknowns."""
    if envelope is None:
        return None
    result = {k: envelope[k] for k in ('type', 'scope', 'mandatory')}
    def project(expr):
        if expr['op'] in ('and', 'or'):
            return {'op': expr['op'], 'args': [project(a) for a in expr['args']]}
        if expr['op'] == 'not':
            return {'op': 'not', 'arg': project(expr['arg'])}
        return {'op': expr['op'], 'field': expr['field'], 'value': expr['value'], **expr['qualifiers']}
    result['expression'] = None if envelope['expression'] is None else project(envelope['expression'])
    return result
