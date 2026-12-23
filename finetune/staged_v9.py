"""CPU prototype of staged extraction from archived F proposals and source text.

No model is called. Narrow source parsing can correct a single unqualified atom.
All other candidate trees retain their original structure and qualifiers.
"""
import re
from copy import deepcopy

from .schema import parse_output, validate_target
from .schema_v2 import from_v1, to_v1, validate_target_v2

EXCEPTION = re.compile(r'\b(?:unless|except(?:ion|ions)?|provided that|if|subject to|only when)\b', re.I)
OBLIGATION = re.compile(r'\b(?:must|shall|required|mandatory|optional|may)\b', re.I)
REQUIREMENT = re.compile(r'\b(?:must|shall|required|mandatory|optional|minimum|maximum|at least|at most|unless|except)\b', re.I)
SENTENCE = re.compile(r'[^\n]+?(?:[.!?;](?=\s+[A-Z]|\s*$)|(?=\n|$))')
NUM = r'\d+(?:,\d{3})*(?:\.\d+)?'
OPS = {'no less than': 'ge', 'not less than': 'ge', 'at least': 'ge', 'minimum of': 'ge',
       'more than': 'gt', 'greater than': 'gt', 'at most': 'le', 'no more than': 'le',
       'not more than': 'le', 'maximum of': 'le', 'less than': 'lt', 'exactly': 'eq'}
OP_PATTERN = '|'.join(re.escape(k) for k in sorted(OPS, key=len, reverse=True))
# Deliberately small grammar. Unit and field must occur in the same clause.
RULES = (
    ('current_ratio', 'financial_ratio', r'current ratio', ''),
    ('availability_percent', 'service_level', r'(?:availability|uptime)', r'(?:%|percent\b)'),
    ('delivery_days', 'technical_specification', r'delivery(?: time| period)?', r'(?:calendar\s+)?days?\b'),
    ('warranty_months', 'technical_specification', r'warranty(?: period)?', r'months?\b'),
    ('response_time_hours', 'service_level', r'response time', r'hours?\b'),
    ('resolution_time_hours', 'service_level', r'resolution time', r'hours?\b'),
)


def detect_spans(text, archived_spans=()):
    """Detect exact source spans, retaining offsets and the origin of each cue."""
    found = {}
    for span in archived_spans:
        if not isinstance(span, str) or not span.strip():
            continue
        for match in re.finditer(re.escape(span), text):
            found[(match.start(), match.end())] = 'archived_f'
    for match in SENTENCE.finditer(text):
        span = match.group().strip()
        if span and REQUIREMENT.search(span):
            start = text.find(span, match.start(), match.end())
            found.setdefault((start, start + len(span)), 'source_rule')
    return [{'start': a, 'end': b, 'text': text[a:b], 'origin': origin,
             'obligation_cues': [m.group() for m in OBLIGATION.finditer(text[a:b])],
             'exception_cues': [m.group() for m in EXCEPTION.finditer(text[a:b])]}
            for (a, b), origin in sorted(found.items())]


def parse_simple_span(span):
    """Parse a narrow explicit threshold; reject complex or qualified clauses."""
    text = span['text']
    if EXCEPTION.search(text) or re.search(r'\b(?:and|or|equivalent|annual|year|years|per|each|prior|preceding|last)\b', text, re.I):
        return None
    cues = OBLIGATION.findall(text)
    if not cues or any(c.casefold() == 'may' for c in cues):
        return None
    mandatory = 'optional' if any(c.casefold() == 'optional' for c in cues) else 'mandatory'
    scope = None
    for name, pattern in (('company', r'\b(?:bidder|bidders|tenderer|tenderers|supplier|company)\b'),
                          ('product', r'\b(?:system|product|solution)\b'),
                          ('contract', r'\bcontract\b')):
        if re.search(pattern, text, re.I):
            if scope is not None:
                return None
            scope = name
    if scope is None:
        return None
    matches = []
    for field, typ, anchor, unit in RULES:
        pattern = (rf'\b{anchor}\b\s*(?:(?:must|shall|be|is|of|at|a|the|minimum|maximum)\s+)*'
                   rf'(?P<op>{OP_PATTERN})\s*(?P<value>{NUM})(?![\w]|\.\d)\s*{unit}')
        for m in re.finditer(pattern, text, re.I):
            value = float(m['value'].replace(',', ''))
            if value.is_integer():
                value = int(value)
            matches.append({'type': typ, 'scope': scope, 'mandatory': mandatory,
                            'expression': {'op': OPS[m['op'].casefold()], 'field': field, 'value': value}})
    return matches[0] if len(matches) == 1 else None


def criterion_stage(target, spans):
    """Expose each proposed atom and its literal source links without changing logic."""
    criteria = []
    def walk(expr, path, logic):
        op = expr['op']
        if op in ('and', 'or'):
            for i, child in enumerate(expr['args']):
                walk(child, f'{path}.args[{i}]', logic + [op])
        elif op == 'not':
            walk(expr['arg'], path + '.arg', logic + [op])
        else:
            value = str(expr['value']).casefold()
            links = [i for i, span in enumerate(spans) if value in span['text'].casefold()]
            criteria.append({'path': path, 'type_proposed': target['type'],
                             'scope_proposed': target['scope'], 'mandatory_proposed': target['mandatory'],
                             'atom': deepcopy(expr), 'logic': logic, 'span_indices': links})
    if target and target['expression'] is not None:
        walk(target['expression'], 'expression', [])
    return criteria


def run(text, raw=None, archived_spans=()):
    spans = detect_spans(text, archived_spans)
    target = parse_output(raw) if isinstance(raw, str) else raw
    if validate_target(target):
        target = None
    criteria = criterion_stage(target, spans)
    # Parse source sentences independently of the proposal. Archived spans may
    # overlap source sentences, so deduplicate by the parsed target.
    parsed = []
    for span in spans:
        proposal = parse_simple_span(span)
        if proposal and proposal not in parsed:
            parsed.append(proposal)
    result = deepcopy(target)
    action = 'preserved' if target else 'no_candidate'
    simple_source = len(parsed) == 1 and len(list(SENTENCE.finditer(text))) == 1
    if simple_source:
        proposal = parsed[0]
        old = target.get('expression') if target else None
        if target and old and set(old) == {'op', 'field', 'value'} and old['field'] == proposal['expression']['field']:
            result, action = proposal, 'source_corrected' if proposal != target else 'preserved'
        elif target and old is None:
            result, action = proposal, 'source_completed'
        elif raw is None:
            result, action = proposal, 'source_only'
    if result is None:
        return {'spans': spans, 'criteria': criteria, 'source_parses': parsed, 'action': action,
                'v2': None, 'v1': None}
    # The proposal envelope is a lossless representation, not a source approval.
    envelope = from_v1(result)
    if validate_target_v2(envelope) or to_v1(envelope) != result:
        raise ValueError('V1 projection lost information')
    return {'spans': spans, 'criteria': criteria, 'source_parses': parsed, 'action': action,
            'v2': envelope, 'v1': to_v1(envelope)}
