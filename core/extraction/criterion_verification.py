"""Conservative source checks for a proposed expression tree.

These checks flag unsupported values and explicit bound conflicts. They cannot
establish semantic correctness or approve a requirement.
"""
import copy
import re
import unicodedata

from finetune.schema import validate_target

NUMBER_WORDS = dict(zip(
    'zero one two three four five six seven eight nine ten eleven twelve'.split(), range(13)))


def normalized(text):
    text = unicodedata.normalize('NFKC', str(text)).casefold().replace('\u00ad', '')
    return ' '.join(text.replace('_', ' ').split())


def leaves(expression, path=()):
    if not isinstance(expression, dict):
        return
    op = expression.get('op')
    if op in ('and', 'or'):
        for index, child in enumerate(expression.get('args', [])):
            yield from leaves(child, path + (index,))
    elif op == 'not':
        yield from leaves(expression.get('arg'), path + ('not',))
    else:
        yield path, expression


def _value_pattern(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        numeric = str(int(value)) if float(value).is_integer() else str(value)
        forms = [re.escape(numeric)]
        if float(value).is_integer():
            forms.append(re.escape(f'{int(value):,}'))
            forms.extend(word for word, n in NUMBER_WORDS.items() if n == value)
        return r'(?<![\w.,])(?:' + '|'.join(forms) + r')(?!\w|[.,]\d)'
    text = normalized(value)
    return r'(?<!\w)' + re.escape(text) + r'(?!\w)' if text else None


def verify_proposal(proposal, excerpt):
    """Return a guarded copy and diagnostics, preserving AND/OR/NOT as a unit.

    A failed leaf makes the whole expression unresolved. No branch is silently
    removed. Qualifier and semantic review remain necessary for every result.
    """
    if validate_target(proposal):
        raise ValueError('A schema-valid proposal is required')
    source = normalized(excerpt)
    findings = []
    hard_failure = False
    for path, leaf in leaves(proposal.get('expression')):
        pattern = _value_pattern(leaf.get('value'))
        matches = list(re.finditer(pattern, source)) if pattern else []
        issues = []
        if pattern and not matches:
            issues.append('value_not_found')
        # Check an explicit exact bound immediately before a numeric value.
        if leaf.get('op') in ('ge', 'gt', 'le', 'lt') and isinstance(leaf.get('value'), (int, float)):
            if matches and all(re.search(r'\b(?:exactly|precisely)\s*$', source[max(0, m.start()-24):m.start()])
                               for m in matches):
                issues.append('explicit_exact_bound_conflict')
        for key, value in leaf.items():
            if key not in ('op', 'field', 'value') and isinstance(value, str):
                if normalized(value) not in source:
                    issues.append('qualifier_needs_review:' + key)
        if 'value_not_found' in issues or 'explicit_exact_bound_conflict' in issues:
            hard_failure = True
        findings.append({'path': list(path), 'issues': issues})
    guarded = copy.deepcopy(proposal)
    if hard_failure:
        guarded['expression'] = None
    return guarded, {'requires_human_review': True, 'expression_unresolved': hard_failure,
                     'leaves': findings}
