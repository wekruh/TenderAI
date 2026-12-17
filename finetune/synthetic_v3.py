"""English synthetic extraction examples with disjoint phrasing by split.

English rows from the historical v2 training corpus are retained. The new
validation and test sets contain only newly authored synthetic templates.
They do not measure real procurement accuracy. No real test labels are used
to generate these examples.
"""
import argparse
import json
import pathlib
import random
import re

from finetune.generate_synthetic import cond, target
from finetune.schema import messages, validate_target

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPLITS = ('train', 'valid', 'test_synthetic')
ROLES = [('project_manager', 'project manager'), ('data_engineer', 'data engineer'),
         ('test_manager', 'test manager'), ('business_analyst', 'business analyst')]
CERTS = ['PMP', 'CISSP', 'CISM', 'PRINCE2 Practitioner', 'ITIL 4 Foundation']
TURKISH_CHARACTERS = re.compile(r'[çğıöşüÇĞİÖŞÜ]')
TURKISH_WORDS = re.compile(
    r'\b(?:istekli\w*|teklif\w*|yuklenici\w*|'
    r'zorunludur|olmalidir|gerekmektedir|bilmelidir|veya|belgesine)\b', re.IGNORECASE
)


def contains_turkish_markers(text):
    """Conservative filter for the known historical Turkish and mixed rows."""
    return bool(TURKISH_CHARACTERS.search(text) or TURKISH_WORDS.search(text))



def make_family(name, rng):
    """Return five independent phrasings and their common target."""
    role, role_text = rng.choice(ROLES)
    years = rng.choice([2, 3, 4, 5, 6, 7])
    amount = rng.randrange(3, 31) * 50000
    money = f'EUR {amount:,}'
    cert, other = rng.sample(CERTS, 2)
    if name == 'turnover_choice':
        texts = [
            f'The bidder must show average annual turnover of at least {money} over the last three years or turnover of at least {money} in the latest year.',
            f'One financial condition must be met: three-year average turnover ≥ {money}; alternatively, latest-year turnover ≥ {money}.',
            f'Eligibility requires either a latest financial year turnover of {money} or an average of at least {money} over the last three years. The latest-year amount is a minimum.',
            f'The minimum is {money}, measured on either the last financial year or the average of the last three years.',
            f'For financial capacity, a bidder qualifies with at least {money} in the latest year. An average of at least {money} over three years is an alternative.',
        ]
        expr = {'op': 'or', 'args': [cond('turnover_average', 'ge', amount, currency='EUR', window_years=3),
                                    cond('turnover_latest_year', 'ge', amount, currency='EUR')]}
        return texts, target('financial_turnover', 'company', 'mandatory', expr)
    if name == 'staff_choice':
        texts = [
            f'The {role_text} must hold either {cert} or {other}.',
            f'For the {role_text}, one certification is required from this list: {cert}; {other}.',
            f'Appointment as {role_text} requires one of the following certificates, {cert} or {other}.',
            f'To meet the {role_text} certification requirement, possession of {cert} suffices, as does {other}.',
            f'A {role_text} without both certificates can qualify with either {cert} alone or {other} alone.',
        ]
        expr = {'op': 'or', 'args': [cond('staff_certifications', 'contains', cert, role=role),
                                    cond('staff_certifications', 'contains', other, role=role)]}
        return texts, target('staff_qualification', 'staff', 'mandatory', expr)
    if name == 'degree_experience':
        texts = [
            f'The {role_text} must have a master degree or at least {years} years of experience.',
            f'For the {role_text}, a master degree is required; {years} or more years of experience may substitute for it.',
            f'Acceptable qualifications for the {role_text} are a master degree and, as an alternative, a minimum of {years} years of experience.',
            f'Either a master degree or {years} years of experience or more is sufficient for the {role_text} qualification.',
            f'The {role_text} qualifies by holding a master degree. Alternatively, experience of at least {years} years meets this requirement.',
        ]
        expr = {'op': 'or', 'args': [cond('degree_level', 'ge', 'master', role=role),
                                    cond('experience_years', 'ge', years, role=role)]}
        return texts, target('staff_qualification', 'staff', 'mandatory', expr)
    if name == 'equivalent':
        texts = [
            'The bidder must hold ISO 9001 certification or an equivalent certification.',
            'Required certification for the company is ISO 9001, with equivalent certificates accepted.',
            'Company certification must be ISO 9001 or its equivalent.',
            'An equivalent certificate may replace ISO 9001 for the company certification requirement.',
            'The company must provide an ISO 9001 certificate; an equivalent certification is acceptable.',
        ]
        return texts, target('certification', 'company', 'mandatory',
                             cond('certifications', 'contains', 'ISO 9001', equivalent_accepted=True))
    if name == 'staff_count_and_years':
        texts = [
            f'Provide at least one {role_text} with a minimum of {years} years of experience.',
            f'The team must include one or more {role_text}s, each with at least {years} years of experience.',
            f'Mandatory staffing: minimum one {role_text}; minimum experience for this role is {years} years.',
            f'The proposed team shall include at least one {role_text} and the person must have {years} years of experience or more.',
            f'Both conditions apply to the team: at least one {role_text}, and at least {years} years of experience for that role.',
        ]
        expr = {'op': 'and', 'args': [cond('staff_count', 'ge', 1, role=role),
                                     cond('experience_years', 'ge', years, role=role)]}
        return texts, target('team_composition', 'staff', 'mandatory', expr)
    if name == 'projects_window':
        count = rng.choice([1, 2, 3, 4])
        texts = [
            f'The tenderer must have completed at least {count} similar projects in the last {years} years.',
            f'Minimum project references: {count} similar completed projects during the previous {years} years.',
            f'A bidder needs {count} or more completed similar projects within the past {years} years.',
            f'For project experience, the minimum is {count} similar projects completed over the preceding {years} years.',
            f'Completion of at least {count} similar projects over the most recent {years} years is required of the bidder.',
        ]
        return texts, target('past_projects', 'company', 'mandatory',
                             cond('similar_projects', 'ge', count, window_years=years))
    if name == 'award_weight':
        weight = rng.choice([20, 30, 40, 50])
        texts = [
            f'Price accounts for {weight}% of the award score.',
            f'Award scoring assigns a weight of {weight}% to price.',
            f'The price criterion carries {weight} percent of the total evaluation score.',
            f'In the award calculation, price contributes {weight}% of the final score.',
            f'For ranking tenders, the weight attached to price is {weight} percent.',
        ]
        return texts, target('award_criterion', 'contract', 'optional', None)
    if name == 'administrative_deadline':
        texts = [
            'Tenders must be submitted through the electronic portal before the published deadline.',
            'The deadline for submitting offers is stated in the contract notice.',
            'The bidder shall upload the signed offer before the submission deadline.',
            'Only electronic submissions received by the stated closing time will be accepted.',
            'An offer received after the closing time will not be accepted.',
        ]
        return texts, target('other', 'company', 'mandatory', None)
    if name == 'vague_experience':
        texts = [
            'The bidder should have relevant experience in the field.',
            'Relevant experience is desirable for the contractor.',
            'Experience in comparable work is preferred; no minimum is specified.',
            'The contracting authority prefers bidders with relevant experience, without a stated minimum.',
            'Prior experience in similar work would be an advantage.',
        ]
        return texts, target('past_projects', 'company', 'optional', None)
    if name == 'quality_threshold':
        score = rng.choice([55, 60, 65, 70])
        texts = [
            f'Tenders scoring below {score}% on quality will be excluded.',
            f'A minimum quality score of {score}% is required to proceed.',
            f'Only offers reaching {score} percent of the quality points proceed to price evaluation.',
            f'For further evaluation, the tender must attain at least {score}% of the quality score.',
            f'Offers with a quality score less than {score} percent are rejected.',
        ]
        return texts, target('award_criterion', 'contract', 'mandatory', None)
    raise ValueError(name)


FAMILIES = ('turnover_choice', 'staff_choice', 'degree_experience', 'equivalent',
            'staff_count_and_years', 'projects_window', 'award_weight',
            'administrative_deadline', 'vague_experience', 'quality_threshold')


def build(seed=173, variants=8, base_path=None):
    """Templates 0-2 train, 3 validation, 4 synthetic test. Preserve v2 history."""
    if variants < 1:
        raise ValueError('variants must be positive')
    rng = random.Random(seed)
    rows = {split: [] for split in SPLITS}
    base_path = pathlib.Path(base_path) if base_path else ROOT / 'data/finetune/train_v2.jsonl'
    historical = [json.loads(line) for line in base_path.read_text(encoding='utf-8').splitlines() if line.strip()]
    rows['train'] = [r for r in historical if not contains_turkish_markers(r['messages'][1]['content'])]
    seen = {re.sub(r'\W+', '', row['messages'][1]['content'].lower()) for row in rows['train']}
    for family in FAMILIES:
        for variant in range(variants):
            texts, tgt = make_family(family, rng)
            errors = validate_target(tgt)
            if errors:
                raise ValueError(f'{family}: {errors}')
            for i, text in enumerate(texts):
                key = re.sub(r'\W+', '', text.lower())
                if key in seen:
                    continue
                seen.add(key)
                split = 'train' if i < 3 else ('valid' if i == 3 else 'test_synthetic')
                rows[split].append({'messages': messages(text, tgt),
                                    'metadata': {'origin': 'synthetic_template', 'family': family,
                                                 'template': f'v3:{family}:{i}', 'version': 3,
                                                 'seed': seed}})
    for split in SPLITS:
        rng.shuffle(rows[split])
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=pathlib.Path, required=True,
                        help='New directory for train.jsonl, valid.jsonl and test_synthetic.jsonl')
    parser.add_argument('--seed', type=int, default=173)
    parser.add_argument('--variants', type=int, default=8)
    args = parser.parse_args()
    rows = build(args.seed, args.variants)
    # Never overwrite existing data.
    args.out.mkdir(parents=True, exist_ok=False)
    for split, records in rows.items():
        with (args.out / f'{split}.jsonl').open('x', encoding='utf-8') as out:
            for row in records:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
        print(split, len(records))


if __name__ == '__main__':
    main()
