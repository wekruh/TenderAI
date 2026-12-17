"""Extend the frozen V3 English corpus with synthetic training clauses.

V3 validation/test remain unchanged. Added procedures and templates occur
only in training. These examples are authored from schema concepts, not
transcriptions of real evaluation excerpts.
"""
import argparse
import json
import pathlib
import random
import re

from finetune.generate_synthetic import cond, target
from finetune.schema import messages, validate_target
from finetune.synthetic_v3 import SPLITS, contains_turkish_markers

ROOT = pathlib.Path(__file__).resolve().parents[1]
FAMILIES = (
    'certificate_alternative', 'certificate_equivalent', 'project_domain',
    'project_value', 'project_unbounded', 'staff_domain', 'staff_role',
    'team_size', 'team_role', 'team_experience', 'qualification_choice',
    'language', 'turnover_specific', 'turnover_choice', 'insurance',
    'data_location', 'privacy', 'warranty', 'delivery', 'service_response',
    'optional_training', 'administrative', 'unclear', 'award',
)
DOMAINS = [('software development', 'software_development'),
           ('data analytics', 'data_analytics'), ('cloud migration', 'cloud_migration'),
           ('network integration', 'network_integration'),
           ('information security', 'information_security')]
ROLES = [('project manager', 'project_manager'), ('test manager', 'test_manager'),
         ('data engineer', 'data_engineer'), ('web designer', 'web_designer'),
         ('solution architect', 'solution_architect')]


def clause(family, rng, style):
    """Create one clause with its source-derived target. Styles vary syntax."""
    domain, domain_id = rng.choice(DOMAINS)
    role, role_id = rng.choice(ROLES)
    years = rng.randint(2, 8)
    count = rng.randint(1, 6)
    amount = rng.randint(12, 240) * 25000
    currency = rng.choice(['EUR', 'GBP', 'USD'])
    money = f'{currency} {amount:,}'
    cert, alt = rng.sample(['ISO 9001', 'ISO 27001', 'ISO 22301', 'ISO 20000-1'], 2)
    AND = lambda *args: {'op': 'and', 'args': list(args)}
    OR = lambda *args: {'op': 'or', 'args': list(args)}
    T = lambda typ, scope, expr, mandatory='mandatory': target(typ, scope, mandatory, expr)
    if family == 'certificate_alternative':
        texts = [
            f'The company shall hold {cert} or {alt}.',
            f'Company certification is required. Either {cert} or {alt} satisfies this condition.',
            f'For the bidder, one of these certificates is mandatory: {cert}; {alt}.',
            f'Possession of either {cert} or {alt} is required from the tenderer.',
        ]
        expr = OR(cond('certifications', 'contains', cert), cond('certifications', 'contains', alt))
        result = T('certification', 'company', expr)
    elif family == 'certificate_equivalent':
        texts = [f'The supplier shall hold {cert} or an equivalent certificate.',
                 f'Company certification must be {cert}; an equivalent is accepted.',
                 f'An equivalent certificate may replace {cert} for the bidder.',
                 f'The bidder must provide {cert} certification or equivalent.']
        result = T('certification', 'company', cond('certifications', 'contains', cert, equivalent_accepted=True))
    elif family in ('project_domain', 'project_value', 'project_unbounded'):
        window = f'within the last {years} years'
        if family == 'project_domain':
            detail = f'in {domain}, as lead contractor'
            attrs = dict(window_years=years, domain=domain_id, leading_role=True)
        elif family == 'project_value':
            detail = f'with a contract value of at least {money}'
            attrs = dict(window_years=years, min_contract_value=amount, currency=currency)
        else:
            detail = ''
            attrs = dict(window_years=years)
        texts = [f'The bidder shall have completed at least {count} projects {detail} {window}.',
                 f'Provide {count} or more completed projects {detail} {window}.',
                 f'Minimum experience for the company: {count} completed projects {detail} {window}.',
                 f'Applicants must demonstrate completion of at least {count} projects {detail} {window}.']
        result = T('past_projects', 'company', cond('similar_projects', 'ge', count, **attrs))
    elif family in ('staff_domain', 'staff_role'):
        detail = f'in {domain}' if family == 'staff_domain' else f'as a {role}'
        attrs = dict(domain=domain_id) if family == 'staff_domain' else dict(role=role_id)
        texts = [f'The proposed specialist must have at least {years} years of experience {detail}.',
                 f'Minimum experience for the proposed specialist is {years} years {detail}.',
                 f'For the specialist, {years} or more years of experience {detail} are required.',
                 f'Applicants shall demonstrate a minimum of {years} years of experience {detail} for the specialist.']
        result = T('staff_experience', 'staff', cond('experience_years', 'ge', years, **attrs))
    elif family == 'team_size':
        texts = [f'The proposed team shall consist of at least {count} people.',
                 f'Minimum team size is {count} staff members.',
                 f'Provide a team of {count} or more people.',
                 f'For the team, a headcount of at least {count} is mandatory.']
        result = T('team_composition', 'staff', cond('staff_count', 'ge', count))
    elif family == 'team_role':
        texts = [f'The team must include at least {count} staff members in the role of {role}.',
                 f'Minimum staffing for the {role} role is {count}.',
                 f'Provide {count} or more people for the {role} role.',
                 f'For the role of {role}, the team shall have at least {count} staff members.']
        result = T('team_composition', 'staff', cond('staff_count', 'ge', count, role=role_id))
    elif family == 'team_experience':
        texts = [f'Provide at least {count} staff members in the role of {role}, each with {years} years of experience or more.',
                 f'The team must include {count} or more {role} staff. Each must have at least {years} years of experience.',
                 f'For the {role} role, both conditions apply: at least {count} staff and at least {years} years of experience per person.',
                 f'Minimum staffing is {count} for the {role} role, with a minimum of {years} years of experience each.']
        result = T('team_composition', 'staff', AND(cond('staff_count', 'ge', count, role=role_id),
                                                    cond('experience_years', 'ge', years, role=role_id)))
    elif family == 'qualification_choice':
        texts = [f'The {role} shall hold a master degree or have at least {years} years of experience.',
                 f'For the {role}, a master degree is required unless the person has {years} years of experience or more.',
                 f'The {role} meets the qualification requirement with either a master degree or a minimum of {years} years of experience.',
                 f'A master degree may be substituted by at least {years} years of experience for the {role}.']
        result = T('staff_qualification', 'staff', OR(cond('degree_level', 'ge', 'master', role=role_id),
                                                       cond('experience_years', 'ge', years, role=role_id)))
    elif family == 'language':
        lang = rng.choice(['English', 'French', 'Spanish', 'German'])
        level = rng.choice(['B1', 'B2', 'C1', 'C2'])
        texts = [f'The {role} must speak {lang} at level {level} or higher.',
                 f'Minimum language level for the {role}: {lang} {level}.',
                 f'For the {role}, {lang} proficiency of at least {level} is required.',
                 f'The {role} shall demonstrate a minimum {lang} level of {level}.']
        result = T('staff_language', 'staff', cond('language_level', 'ge', level, role=role_id, language=lang))
    elif family == 'turnover_specific':
        texts = [f'The bidder shall have average annual turnover in {domain} of at least {money} over the last {years} years.',
                 f'Minimum average annual {domain} turnover over {years} years: {money}.',
                 f'In the last {years} years, the company must average at least {money} in annual turnover from {domain}.',
                 f'For {domain}, the bidder requires a yearly turnover average of {money} or more over {years} years.']
        result = T('financial_turnover', 'company', cond('specific_turnover_average', 'ge', amount,
                   currency=currency, window_years=years, domain=domain_id))
    elif family == 'turnover_choice':
        texts = [f'The bidder must show average annual turnover of at least {money} over {years} years or latest-year turnover of at least {money}.',
                 f'Financial capacity requires either {money} average annual turnover over {years} years or {money} in the latest financial year.',
                 f'The minimum turnover is {money}, measured in the latest year or as an average over the last {years} years.',
                 f'One condition suffices: latest financial year turnover of at least {money}, or an average of at least {money} over {years} years.']
        result = T('financial_turnover', 'company', OR(cond('turnover_average', 'ge', amount, currency=currency, window_years=years),
                                                        cond('turnover_latest_year', 'ge', amount, currency=currency)))
    elif family == 'insurance':
        kind = rng.choice(['professional indemnity', 'public liability'])
        texts = [f'The contractor shall maintain {kind} insurance with cover of at least {money}.',
                 f'Minimum {kind} insurance cover for the company is {money}.',
                 f'The company must carry {kind} insurance of {money} or more.',
                 f'Insurance requirement: {kind} cover no lower than {money}.']
        result = T('insurance', 'company', cond('insurance_cover', 'ge', amount, currency=currency, insurance_type=kind))
    elif family == 'data_location':
        loc = rng.choice(['EU', 'EEA'])
        texts = [f'All contract data must be stored in the {loc}.',
                 f'The location for storage of contract data shall be the {loc}.',
                 f'Contract data storage is restricted to the {loc}.',
                 f'The contractor shall store the contract data in the {loc}.']
        result = T('data_protection', 'contract', cond('data_location', 'eq', loc))
    elif family == 'privacy':
        texts = ['The contract processing must comply with GDPR.',
                 'GDPR compliance is mandatory for processing under the contract.',
                 'Processing of personal data under this contract shall comply with GDPR.',
                 'The contractor must ensure GDPR compliance for contract processing.']
        result = T('data_protection', 'contract', cond('gdpr_compliance', 'eq', True))
    elif family == 'warranty':
        months = rng.choice([12, 18, 24, 30, 36, 48])
        texts = [f'The product shall carry a warranty of at least {months} months.',
                 f'Minimum product warranty: {months} months.',
                 f'A warranty lasting {months} months or longer is required for the product.',
                 f'The supplied product must have a minimum warranty period of {months} months.']
        result = T('technical_specification', 'product', cond('warranty_months', 'ge', months))
    elif family == 'delivery':
        days = rng.randint(7, 90)
        texts = [f'Delivery under the contract must occur within {days} days.',
                 f'The maximum delivery period is {days} days.',
                 f'Goods shall be delivered no later than {days} days after order.',
                 f'The contract allows at most {days} days for delivery.']
        result = T('service_level', 'contract', cond('delivery_days', 'le', days))
    elif family == 'service_response':
        hours = rng.choice([1, 2, 4, 8, 12, 24])
        priority = rng.choice(['high', 'critical'])
        texts = [f'For {priority} incidents the response time shall not exceed {hours} hours.',
                 f'Maximum response time for {priority} incidents is {hours} hours.',
                 f'The service must respond to {priority} incidents within {hours} hours.',
                 f'For incidents of {priority} priority, a response within {hours} hours is mandatory.']
        result = T('service_level', 'contract', cond('response_time_hours', 'le', hours, priority=priority))
    elif family == 'optional_training':
        texts = ['Additional training for users would be welcome.',
                 'The authority would welcome optional user training.',
                 'User training is desirable but is not required.',
                 'Offers may include supplementary training for users.']
        result = T('other', 'contract', None, 'optional')
    elif family == 'administrative':
        texts = ['The offer must be uploaded through the procurement portal.',
                 'Submission through the electronic portal is mandatory.',
                 'The bidder shall submit the signed offer via the portal.',
                 'Only offers submitted through the portal will be accepted.']
        result = T('other', 'company', None)
    elif family == 'unclear':
        texts = [f'Information about possible {domain} arrangements may be provided later.',
                 f'The authority will clarify the {domain} arrangements in a future notice.',
                 f'Further details concerning {domain} are pending.',
                 f'The arrangements for {domain} remain under discussion.']
        result = T('other', 'unknown', None, 'unclear')
    elif family == 'award':
        weight = rng.choice([20, 25, 30, 40, 50, 60])
        texts = [f'Price carries {weight}% of the award score.',
                 f'The award evaluation assigns price a weight of {weight} percent.',
                 f'In the award scoring, price accounts for {weight}% of the total.',
                 f'The price criterion has a weight of {weight}% in ranking offers.']
        result = T('award_criterion', 'contract', None, 'optional')
    else:
        raise ValueError(family)
    return texts[style], result


def normalized(text):
    return re.sub(r'\W+', '', text.casefold())


def build(seed=419, base_dir=None):
    base_dir = pathlib.Path(base_dir) if base_dir else ROOT / 'data/finetune/v3'
    rows = {s: [json.loads(line) for line in (base_dir / f'{s}.jsonl').read_text(encoding='utf-8').splitlines()
                if line.strip()] for s in SPLITS}
    seen = {normalized(r['messages'][1]['content']) for group in rows.values() for r in group}
    rng = random.Random(seed)
    added = []
    for family in FAMILIES:
        for index in range(48):
            # Pair different criterion families in one training-only procedure.
            family_index = FAMILIES.index(family)
            procedure = f'SYN-V4-{family_index % 12:02d}-{index:03d}'
            for attempt in range(500):
                style = (index + attempt) % 4
                text, tgt = clause(family, rng, style)
                if family in ('optional_training', 'administrative', 'certificate_equivalent', 'privacy'):
                    # Fixed clauses cannot be safely multiplied without introducing duplicates.
                    # Add meaningful synthetic section context to distinguish documents.
                    section = rng.choice(['network operations', 'platform support', 'service transition',
                                          'application hosting', 'records management', 'technical support',
                                          'infrastructure operations', 'systems integration'])
                    text = f'For the {section} lot: {text}'
                key = normalized(text)
                if key not in seen:
                    break
            else:
                # Fixed wording families have a finite number of distinct clauses.
                # Skip exhausted combinations rather than duplicate data.
                continue
            errors = validate_target(tgt)
            if errors or contains_turkish_markers(text):
                raise ValueError(f'{family}: {errors}')
            seen.add(key)
            added.append({'messages': messages(text, tgt), 'metadata': {
                'origin': 'synthetic_template', 'family': family,
                'template': f'v4:{family}:{style}', 'version': 4,
                'seed': seed, 'procedure': procedure,
                'document': f'{procedure}-DOC', 'page': family_index // 12 + 1,
                'source_kind': 'synthetic',
            }})
    rng.shuffle(added)
    rows['train'].extend(added)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=pathlib.Path)
    parser.add_argument('--seed', type=int, default=419)
    args = parser.parse_args()
    rows = build(args.seed)
    args.out.mkdir(parents=True, exist_ok=False)
    for split in SPLITS:
        with (args.out / f'{split}.jsonl').open('x', encoding='utf-8') as out:
            for row in rows[split]:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
        print(split, len(rows[split]))


if __name__ == '__main__':
    main()
