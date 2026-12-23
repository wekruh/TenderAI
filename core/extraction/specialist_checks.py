"""Specialist checks for explicit source conflicts in structured proposals."""
import re
from core.extraction.criterion_verification import leaves, normalized
from finetune.schema import validate_target

CURRENCY = r'(EUR|GBP|USD|€|£|\$)'
AMOUNT = r'(\d+(?:,\d{3})*(?:\.\d+)?)'
CODES = {'€': 'EUR', '£': 'GBP', '$': 'USD'}


def check_specialists(proposal, excerpt):
    """Flag explicit conflicts without rewriting individual logical branches."""
    if validate_target(proposal):
        raise ValueError('Schema-valid proposal required')
    source = normalized(excerpt)
    currencies = set()
    for pattern, reverse in ((rf'{CURRENCY}\s*{AMOUNT}', False),
                             (rf'{AMOUNT}\s*{CURRENCY}', True)):
        for match in re.finditer(pattern, excerpt, re.I):
            currency, amount = match.groups()[::-1] if reverse else match.groups()
            currencies.add((float(amount.replace(',', '')), CODES.get(currency, currency.upper())))
    findings = []
    for path, leaf in leaves(proposal.get('expression')):
        field, value = leaf.get('field'), leaf.get('value')
        issues = []
        if field in ('turnover_latest_year', 'turnover_average', 'specific_turnover_average',
                     'net_equity', 'insurance_cover'):
            currency = leaf.get('currency')
            matched = {c for n, c in currencies if n == value}
            if currency and matched and currency.upper() not in matched:
                issues.append('explicit_currency_conflict')
        if field in ('certifications', 'staff_certifications') and isinstance(value, str):
            iso = re.fullmatch(r'iso(?:/iec)?\s*(\d+)', value.strip(), re.I)
            if iso and not re.search(r'\biso(?:/iec)?\s*' + iso[1] + r'\b', source):
                issues.append('certification_identifier_absent')
        if field in ('experience_years', 'similar_projects') and isinstance(value, (int, float)):
            if field == 'experience_years':
                unit = r'years?'
            else:
                unit = r'(?:similar\s+)?(?:projects?|contracts?)'
            n = re.escape(str(int(value) if float(value).is_integer() else value))
            if not re.search(r'(?<!\w)' + n + r'\s+' + unit + r'\b', source):
                issues.append('count_unit_needs_review')
        if issues:
            findings.append({'path': list(path), 'issues': issues})
    # Only explicit currency contradictions resolve the entire tree to unknown.
    hard = any('explicit_currency_conflict' in f['issues'] for f in findings)
    result = dict(proposal)
    if hard:
        result['expression'] = None
    return result, {'findings': findings, 'unresolved': hard, 'requires_review': True}
