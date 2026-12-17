"""Requirement extraction with the fine-tuned adapter (FT-003), plus the bridge to the decision engine.

The model only *suggests* a structured requirement. The output is schema-checked,
shown to the user, and eligibility is decided by the deterministic engine from
company facts the user provides. Missing facts stay ``unknown``.

Heavy dependencies (torch, transformers, peft) are imported lazily so the rest of
the app and the tests run without them. Install with ``pip install -r requirements-model.txt``.
"""
import copy
import json
import re
import time

from finetune.schema import FIELDS, messages, parse_output, validate_target

from core.models.local_model import DEFAULT_ADAPTER, DEFAULT_BASE, LocalModel

# Qualifiers that change what a fact means (a project manager's experience is a
# different fact from a developer's). They become part of the fact key.
KEY_QUALIFIERS = ('role', 'language', 'domain', 'window_years', 'priority', 'insurance_type', 'criterion')
# Qualifiers the engine checks directly against the fact.
ENGINE_QUALIFIERS = ('currency', 'equivalent_accepted')


class RequirementExtractor:
    """Requirement extraction on a (shared) LocalModel."""

    def __init__(self, base_model=DEFAULT_BASE, adapter=DEFAULT_ADAPTER, device=None, max_new_tokens=320, model=None):
        self.lm = model or LocalModel(base_model, adapter, device)
        self.max_new_tokens = max_new_tokens

    @property
    def has_adapter(self):
        return self.lm.has_adapter

    def load(self):
        self.lm.load()
        return self

    def extract(self, excerpt, use_adapter=True):
        """Return {'raw', 'parsed', 'errors', 'seconds', 'model'} for one excerpt."""
        self.load()
        start = time.time()
        raw = self.lm.chat(messages(excerpt), adapter=use_adapter, max_new_tokens=self.max_new_tokens)
        parsed = parse_output(raw)
        errors = validate_target(parsed) if parsed is not None else ['output is not a JSON object']
        return {'raw': raw, 'parsed': parsed, 'errors': errors, 'seconds': round(time.time() - start, 2),
                'model': self.lm.label(use_adapter)}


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


_NUMBER_WORDS = dict(zip(
    ('one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'),
    range(1, 13)))
_COUNT = r'(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)(?:\s*\(\d+\))?'
_PERIOD = re.compile(rf'\b(?:last|past|previous|preceding)\s+({_COUNT})\s+(?:financial\s+)?years\b', re.I)
_COMPARISONS = {
    'at least': 'ge', 'minimum of': 'ge', 'no less than': 'ge',
    'above': 'gt', 'greater than': 'gt', 'more than': 'gt', 'exceeding': 'gt',
    'at most': 'le', 'maximum of': 'le', 'no more than': 'le', 'up to': 'le',
    'less than': 'lt', 'below': 'lt',
}
_COMPARISON = re.compile(
    r'\b(' + '|'.join(sorted(_COMPARISONS, key=len, reverse=True)) + r')\s+'
    r'(?:(?:EUR|USD|GBP|TRY|€|\$|£)\s*)?'
    r'(\d{1,3}(?:[ ,]\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|'
    r'one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
    r'(?:\s*\((\d+)\))?(?:\s+(million|billion))?(?!\w)', re.I)
_MONEY_FIELDS = {'turnover_average', 'turnover_latest_year', 'specific_turnover_average',
                 'net_equity', 'insurance_cover'}
_TIME_FIELDS = {'response_time_hours': 'hours', 'resolution_time_hours': 'hours',
                'delivery_days': 'days', 'warranty_months': 'months', 'experience_years': 'years'}
_TIME_SUBJECTS = {
    'response_time_hours': r'\b(?:respond\w*|response|reply|acknowledg\w*|return|send back)\b',
    'resolution_time_hours': r'\b(?:resolv\w*|resolution|repair\w*|fix\w*|restor\w*)\b',
    'delivery_days': r'\b(?:deliver\w*|delivery|submit\w*|submission)\b',
    'warranty_months': r'\b(?:warrant\w*|guarantee\w*)\b',
    'experience_years': r'\bexperience\b',
}
_TIME_QUANTITY = re.compile(
    r'\b(?P<count>\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)'
    r'(?:\s*\((?P<paren>\d+)\))?\s+(?:(?:working|business|calendar)\s+)?'
    r'(?P<unit>hours?|days?|weeks?|months?|years?)\b', re.I)


def _time_unit_warnings(leaves, text):
    """Flag explicit unit conflicts without converting or rewriting values.

    Match the same numeric value first, then narrow by explicit subject when
    possible. Ambiguous quantities in the expected unit prevent a warning.
    """
    quantities = []
    for match in _TIME_QUANTITY.finditer(text):
        value = _source_number(match.group('count'), match.group('paren'))
        if value is not None:
            clause, _ = _source_clause(text, match.start(), match.end())
            phrase = re.sub(r'\s+', ' ', match.group(0))
            quantities.append((value, match.group('unit').casefold().rstrip('s'), phrase, clause))
    warnings = []
    for leaf in leaves:
        field = leaf.get('field')
        if field not in _TIME_FIELDS or isinstance(leaf.get('value'), bool):
            continue
        expected = _TIME_FIELDS[field].rstrip('s')
        matches = [(unit, phrase, clause) for value, unit, phrase, clause in quantities
                   if value == leaf.get('value')]
        subject_matches = [item for item in matches if re.search(_TIME_SUBJECTS[field], item[2], re.I)]
        if subject_matches:
            matches = subject_matches
        if matches and all(unit != expected for unit, _, _ in matches):
            source_units = ', '.join(dict.fromkeys(phrase for _, phrase, _ in matches))
            warnings.append(f'Source states {source_units}; {field} uses {_TIME_FIELDS[field]}. '
                            'The unit requires review.')
    return warnings


def _source_clause(text, start, end):
    """Return the local clause containing a comparison and its offset."""
    left, right = 0, len(text)
    for boundary in re.finditer(r'\b(?:and|or)\b|(?<=[.!?])\s+|\n\s*\n', text, re.I):
        if boundary.end() <= start:
            left = boundary.end()
        elif boundary.start() >= end:
            right = boundary.start()
            break
    return text[left:right], left


def _numeric_fields(clause):
    """Recognize only explicit subjects used by the extraction schema."""
    fields = set()
    if re.search(r'\bturnover\b', clause, re.I):
        if re.search(r'\b(?:latest|last|most recent)\s+(?:financial\s+)?year\b', clause, re.I):
            fields.add('turnover_latest_year')
        elif re.search(r'\baverage\b', clause, re.I):
            fields.update(('turnover_average', 'specific_turnover_average'))
    if re.search(r'\bprojects?\b', clause, re.I):
        fields.add('similar_projects')
    if (re.search(r'\byears?\s+(?:of\s+)?(?:professional\s+)?experience\b|\bexperience\b.*\byears?\b', clause, re.I)
            or not fields and re.search(r'\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+years?\b', clause, re.I)):
        fields.add('experience_years')
    if re.search(r'\b(?:employees?|staff|engineers?|experts?|consultants?|personnel)\b', clause, re.I):
        fields.add('staff_count')
    if re.search(r'\bnet equity\b', clause, re.I):
        fields.add('net_equity')
    if re.search(r'\binsurance\b', clause, re.I):
        fields.add('insurance_cover')
    return fields


def _preview_grounded(expression, text):
    """Require explicit, locally matching evidence before showing a draft calculation.

    This deliberately handles only simple English clauses. More complex text
    remains available for human inspection without a calculated preview.
    """
    if not isinstance(text, str) or not text.strip() or not isinstance(expression, dict):
        return False
    # "No more/less than" are comparison phrases, not negations.
    polarity_text = re.sub(r'\bno (?:more|less) than\b', '', text, flags=re.I)
    if re.search(r'\b(?:not|no|without|unless|except|neither|nor|optional|desirable|preferred|recommended|may|should)\b',
                 polarity_text, re.I):
        return False
    if expression.get('op') in ('and', 'or'):
        leaves = expression.get('args') or []
        if any(not isinstance(leaf, dict) or leaf.get('op') in ('and', 'or', 'not') for leaf in leaves):
            return False
        connective = expression['op']
    else:
        leaves, connective = [expression], None
    comparisons = list(_COMPARISON.finditer(text))
    spans, used = [], set()
    for leaf in leaves:
        field, value, op = leaf.get('field'), leaf.get('value'), leaf.get('op')
        span = None
        if field in _MONEY_FIELDS or FIELDS.get(field, (None,))[0] == 'number':
            for index, match in enumerate(comparisons):
                if index in used:
                    continue
                clause, _ = _source_clause(text, match.start(), match.end())
                if field not in _numeric_fields(clause):
                    continue
                if re.match(r'\s+years?\b', text[match.end():], re.I) and field != 'experience_years':
                    continue
                if _source_number(match.group(2), match.group(3), match.group(4)) != value:
                    continue
                if _COMPARISONS[match.group(1).casefold()] != op:
                    continue
                if field in _MONEY_FIELDS:
                    currencies = set(re.findall(r'\b(?:EUR|USD|GBP|TRY)\b|[€$£]', clause, re.I))
                    symbols = {'€': 'EUR', '$': 'USD', '£': 'GBP'}
                    currencies = {symbols.get(c, c.upper()) for c in currencies}
                    if not leaf.get('currency') or currencies != {str(leaf['currency']).upper()}:
                        continue
                years = _period_years(clause)
                if leaf.get('window_years') != years and (years is not None or leaf.get('window_years') is not None):
                    continue
                qualifiers = [k for k in ('role', 'domain', 'insurance_type', 'priority', 'criterion', 'leading_role')
                              if leaf.get(k) is not None]
                if any(not isinstance(leaf[k], str) or not re.search(
                    r'\b' + r'[\s_-]+'.join(re.escape(p) for p in re.split(r'[\s_-]+', leaf[k])) + r'\b',
                    clause, re.I) for k in qualifiers):
                    continue
                if field == 'experience_years' and not leaf.get('role'):
                    continue
                if field == 'staff_count' and re.search(r'\b(?:engineers?|experts?|consultants?)\b', clause, re.I) and not leaf.get('role'):
                    continue
                span = match.span()
                used.add(index)
                break
        elif field in ('certifications', 'staff_certifications') and op in ('eq', 'contains') and isinstance(value, str):
            if not re.fullmatch(r'ISO(?:/IEC)?\s*\d{4,5}(?:\s+compliant)?', value, re.I):
                return False
            pattern = r'\b' + r'\s+'.join(re.escape(part) for part in value.split()) + r'\b'
            match = re.search(pattern, text, re.I)
            if match:
                clause, _ = _source_clause(text, match.start(), match.end())
                if any(leaf.get(k) for k in ('role', 'language', 'domain', 'criterion', 'priority', 'insurance_type')):
                    return False
                if leaf.get('equivalent_accepted'):
                    if not re.search(r'\b(?:or\s+(?:an?\s+)?equivalent)\b', text[match.end():match.end() + 45], re.I):
                        return False
                span = match.span()
        if span is None:
            return False
        spans.append(span)
    # Every explicit numeric comparison must be represented in the expression.
    if len(used) != len(comparisons):
        return False
    spans.sort()
    remaining = re.sub(r'\bor\s+(?:an?\s+)?equivalent\b', '', text, flags=re.I)
    joins = [j.casefold() for j in re.findall(r'\b(and|or)\b', remaining, re.I)]
    if joins != [connective] * (len(spans) - 1):
        return False
    if len(spans) > 1:
        for left, right in zip(spans, spans[1:]):
            if left[1] > right[0]:
                return False
            joins = re.findall(r'\b(and|or)\b', text[left[1]:right[0]], re.I)
            if [j.casefold() for j in joins] != [connective]:
                return False
    return bool(spans)


def _source_number(value, parenthetical=None, scale=None):
    """Read common English counts and amounts, rejecting inconsistent counts."""
    try:
        number = _NUMBER_WORDS.get(value.casefold())
        if number is None:
            number = float(value.replace(',', '').replace(' ', ''))
        if parenthetical and number != int(parenthetical):
            return None
        return number * {'million': 1_000_000, 'billion': 1_000_000_000}.get((scale or '').casefold(), 1)
    except ValueError:
        return None


def _period_years(text):
    match = _PERIOD.search(text)
    return _source_number(match.group(1).split('(')[0].strip(),
                          re.search(r'\((\d+)\)', match.group(1)).group(1)
                          if '(' in match.group(1) else None) if match else None


def _pair_operator(expr, first, second):
    """Find the logical operator joining two distinct fields in a valid tree."""
    if not isinstance(expr, dict) or expr.get('op') not in ('and', 'or'):
        return None
    children = expr.get('args') or []
    groups = [{c.get('field') for c in conditions(child)} for child in children if isinstance(child, dict)]
    for child, fields in zip((c for c in children if isinstance(c, dict)), groups):
        if first in fields and second in fields:
            return _pair_operator(child, first, second)
    if any(first in group for group in groups) and any(second in group for group in groups):
        return expr['op']
    return None


def _has_alternative(expr, left, right):
    """Check whether distinct OR branches contain the two stated conditions."""
    if not isinstance(expr, dict) or expr.get('op') not in ('and', 'or'):
        return False
    children = [child for child in expr.get('args') or [] if isinstance(child, dict)]
    if expr['op'] == 'or':
        groups = [list(conditions(child)) for child in children]
        if any(any(left(leaf) for leaf in a) and any(right(leaf) for leaf in b)
               for i, a in enumerate(groups) for j, b in enumerate(groups) if i != j):
            return True
    return any(_has_alternative(child, left, right) for child in children)


def comparison_warnings(expression, text):
    """Flag explicit English source mismatches where the clause is recognizable.

    This is a conservative set of checks for common clauses. An empty list
    does not establish that the extracted expression is complete or correct.
    """
    if not isinstance(text, str) or not isinstance(expression, dict):
        return []
    leaves = list(conditions(expression))
    warnings = _time_unit_warnings(leaves, text)
    for match in _COMPARISON.finditer(text):
        value = _source_number(match.group(2), match.group(3), match.group(4))
        expected = _COMPARISONS[match.group(1).casefold()]
        if value is None:
            continue
        clause, _ = _source_clause(text, match.start(), match.end())
        subject_fields = _numeric_fields(clause)
        has_currency = bool(re.search(r'\b(?:EUR|USD|GBP|TRY)\b|[€$£]', match.group(0), re.I))
        years_after = bool(re.match(r'\s+years?\b', text[match.end():], re.I))
        for leaf in leaves:
            field = leaf.get('field')
            if field not in subject_fields:
                continue
            if has_currency and field in FIELDS and field not in _MONEY_FIELDS:
                continue
            if years_after and field in FIELDS and field != 'experience_years':
                continue
            if leaf.get('value') == value and leaf.get('op') in ('ge', 'gt', 'le', 'lt', 'eq') and leaf['op'] != expected:
                warnings.append(f'Source {match.group(0)!r} requires {expected}; the model proposed {leaf["op"]}.')

    # Only infer a turnover alternative when both sides explicitly identify
    # the average and the latest year in the same sentence.
    turnover_fields = ('turnover_average', 'specific_turnover_average', 'turnover_latest_year')
    for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n\s*\n', text):
        parts = re.split(r'\bor\b', sentence, flags=re.I)
        if len(parts) != 2 or not re.search(r'\bturnover\b', sentence, re.I):
            continue
        average = next((p for p in parts if re.search(r'\baverage\b', p, re.I) and re.search(r'\bturnover\b', p, re.I)), None)
        latest = next((p for p in parts if re.search(r'\b(?:latest|last|most recent)\s+(?:financial\s+)?year\b', p, re.I)), None)
        if average is None or latest is None or average == latest:
            continue
        fields = {leaf.get('field') for leaf in leaves}
        average_field = next((field for field in turnover_fields[:2] if field in fields), None)
        if not average_field or 'turnover_latest_year' not in fields:
            warnings.append('Source specifies average and latest-year turnover alternatives; the model omitted one.')
        elif _pair_operator(expression, average_field, 'turnover_latest_year') != 'or':
            warnings.append('Source joins the turnover alternatives with OR.')
        else:
            for part, field in ((average, average_field), (latest, 'turnover_latest_year')):
                amounts = [m for m in _COMPARISON.finditer(part)
                           if re.search(r'\b(?:EUR|USD|GBP|TRY)\b|[€$£]', m.group(0), re.I)]
                if len(amounts) != 1:
                    continue
                match = amounts[0]
                value = _source_number(match.group(2), match.group(3), match.group(4))
                matching = [leaf for leaf in leaves if leaf.get('field') == field]
                if value is not None and len(matching) == 1 and matching[0].get('value') != value:
                    warnings.append(f'Source specifies {match.group(0)!r} for {field}; the model changed the amount.')

    # Associate periods with the same clause as their subject. Skip clauses
    # mentioning both projects and turnover because the attachment is ambiguous.
    for clause in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n\s*\n|\bor\b', text, flags=re.I):
        years = _period_years(clause)
        if years is None:
            continue
        turnover = bool(re.search(r'\b(?:average|yearly|annual)\b.*\bturnover\b|\bturnover\b.*\baverage\b', clause, re.I))
        projects = bool(re.search(r'\bprojects?\b', clause, re.I))
        if turnover == projects:
            continue
        fields = turnover_fields[:2] if turnover else ('similar_projects',)
        candidates = [leaf for leaf in leaves if leaf.get('field') in fields]
        if len(candidates) == 1 and candidates[0].get('window_years') != years:
            warnings.append(f'Source specifies a {years:g}-year period; the model omitted or changed it.')

    # An explicitly accepted equivalent is represented by the schema flag.
    for match in re.finditer(r'\bISO(?:/IEC)?\s*\d{4,5}\s*(?:certification|certificate|standard)?\s+or\s+(?:an?\s+)?equivalent\b', text, re.I):
        code = re.search(r'ISO(?:/IEC)?\s*\d{4,5}', match.group(), re.I).group()
        norm = lambda s: re.sub(r'\s+', '', str(s)).casefold()
        matching = [leaf for leaf in leaves if leaf.get('field') in ('certifications', 'staff_certifications')
                    and norm(leaf.get('value')) == norm(code)]
        if not any(leaf.get('equivalent_accepted') is True for leaf in matching):
            warnings.append(f'Source accepts an equivalent to {code}; the model omitted that option.')

    # Compliance and certification can be distinct alternatives in the source.
    for match in re.finditer(r'\bor\s+(?:be|remain)\s+(ISO(?:/IEC)?\s*\d{4,5})\s+compliant\b', text, re.I):
        code = re.sub(r'\s+', '', match.group(1)).casefold()
        preceding = re.split(r'[.!?\n]', text[:match.start()])[-1]
        if code not in re.sub(r'\s+', '', preceding).casefold():
            continue

        def certified(leaf):
            value = re.sub(r'\s+', '', str(leaf.get('value'))).casefold()
            return leaf.get('field') in ('certifications', 'staff_certifications') and value == code

        def compliant(leaf):
            value = re.sub(r'\s+', '', str(leaf.get('value'))).casefold()
            return (leaf.get('field') in ('certifications', 'staff_certifications')
                    and value in (code + 'compliant', code + 'compliance'))

        if not _has_alternative(expression, certified, compliant):
            warnings.append(f'Source separately accepts {match.group(1)} compliance; the model omitted that alternative.')
    return list(dict.fromkeys(warnings))


def assess_extracted(parsed, facts, source):
    """Run the engine on a model suggestion. Always provisional; never human-verified."""
    from core.decision_engine.validated import assess_requirement
    if not parsed or validate_target(parsed):
        return {'status': 'unknown', 'provisional': True, 'reason': 'model output failed schema validation'}
    if parsed.get('expression') is None:
        return {'status': 'unknown', 'provisional': True, 'reason': 'no checkable condition in the excerpt'}
    if '"op": "not"' in json.dumps(parsed['expression']):
        return {'status': 'unknown', 'provisional': True, 'reason': 'negated conditions are not supported by the engine'}
    if comparison_warnings(parsed.get('expression'), source.get('original_text')):
        return {'status': 'unknown', 'provisional': True, 'reason': 'source comparison mismatch'}
    if not _preview_grounded(parsed['expression'], source.get('original_text')):
        return {'status': 'unknown', 'provisional': True, 'reason': 'source conditions require review'}
    requirement = {**source, 'expression': to_engine(copy.deepcopy(parsed['expression'])), 'verification_status': 'machine_extracted'}
    return assess_requirement(requirement, facts)
