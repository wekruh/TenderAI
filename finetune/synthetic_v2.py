"""Training data v2: run-1 training data plus train-only templates for the gaps found in run 1.

Run-1 error analysis (results/finetune/README.md) showed three coverage gaps:
  1. "X or equivalent" was split into a second alternative (equivalent_accepted not learned);
  2. clauses with "alternatively" / "either ... or" were marked optional;
  3. weaker Turkish handling, and an invented field for award-criterion thresholds.

The added templates are TRAIN-ONLY and generated with a separate random stream, so
valid.jsonl and test_synthetic.jsonl stay byte-identical to run 1 and the two runs are
comparable. These templates were written after seeing run-1 test errors; report that.

Usage: python finetune/synthetic_v2.py   -> data/finetune/train_v2.jsonl
"""
import json
import pathlib
import random
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import finetune.generate_synthetic as g
from finetune.schema import messages, validate_target

cond, target = g.cond, g.target


def v2_equivalent(r, t):
    txt, key = r.choice(g.COMPANY_CERTS)
    texts = [
        f'The tenderer must be certified {txt} or equivalent.',
        f'Valid {txt} certificate (or equivalent).',
        f'Certification: {txt} or equivalent accepted.',
        f'{txt} or an equivalent certificate issued by an accredited body is required.',
        f'Tenderers must hold {txt} certification, or equivalent.',
        f'İsteklinin {txt} veya eşdeğer bir belgeye sahip olması gerekmektedir.',
        f'The contractor shall be {txt} certified (equivalent certifications will be accepted).',
        f'Proof of {txt} or equivalent is mandatory.',
    ]
    return texts[t], target('certification', 'company', 'mandatory', cond('certifications', 'contains', key, equivalent_accepted=True))


def v2_staff_equivalent(r, t):
    key, role = r.choice(g.ROLES); cert = r.choice(g.STAFF_CERTS)
    texts = [
        f'The {role} must be {cert} certified or equivalent.',
        f'{role}: {cert} (or equivalent) required.',
        f'Önerilen {dict(g.TR_ROLES).get(key, "Proje Yöneticisi")} {cert} veya eşdeğeri bir sertifikaya sahip olmalıdır.',
        f'The {role} shall hold {cert} or an equivalent certification.',
    ]
    if t == 2 and key not in dict(g.TR_ROLES):
        key = 'project_manager'
    return texts[t], target('staff_qualification', 'staff', 'mandatory',
                            cond('staff_certifications', 'contains', cert, role=key, equivalent_accepted=True))


def v2_mandatory_alternatives(r, t):
    key, role = r.choice(g.ROLES); y = r.choice([5, 7, 10]); dtxt, level = r.choice(g.DEGREES)
    c1, c2 = r.sample(g.STAFF_CERTS, 2)
    cur = r.choice(['EUR', 'EUR', 'USD']); v = g.amount(200_000, 2_000_000, 50_000)
    m = g.money_text(v, cur) if cur != 'TRY' else ''
    texts = [
        f'The {role} must hold either {c1} or {c2} certification.',
        f'Either a degree ({dtxt.replace("a ", "", 1)}) or {y} years of experience is required for the {role}; one of the two is mandatory.',
        f'The {role} shall have {dtxt}; alternatively, {y} years of relevant experience will be accepted.',
        f'Tenderers must meet one of the following: (a) average annual turnover over the last three years of at least {m}; or (b) turnover of at least {m} in the last financial year.',
        f'Mandatory: {c1} or {c2} certificate for the {role}.',
        f'{dict(g.TR_ROLES).get(key, "Proje Yöneticisi")} için {c1} veya {c2} sertifikalarından biri zorunludur.',
    ]
    if t == 5 and key not in dict(g.TR_ROLES):
        key = 'project_manager'
    if t in (0, 4, 5):
        expr = {'op': 'or', 'args': [cond('staff_certifications', 'contains', c1, role=key), cond('staff_certifications', 'contains', c2, role=key)]}
        return texts[t], target('staff_qualification', 'staff', 'mandatory', expr)
    if t in (1, 2):
        expr = {'op': 'or', 'args': [cond('degree_level', 'ge', level, role=key), cond('experience_years', 'ge', y, role=key)]}
        return texts[t], target('staff_qualification', 'staff', 'mandatory', expr)
    expr = {'op': 'or', 'args': [cond('turnover_average', 'ge', v, currency=cur, window_years=3), cond('turnover_latest_year', 'ge', v, currency=cur)]}
    return texts[t], target('financial_turnover', 'company', 'mandatory', expr)


def v2_turkish(r, t):
    v = g.amount(1_000_000, 50_000_000, 250_000); tl = g.money_text(v, 'TRY', True); n = r.choice([1, 2, 3]); w = r.choice([3, 5])
    texts = [
        f'İsteklinin son üç yıla ait yıllık ortalama cirosunun {tl} tutarından az olmaması gerekir.',
        f'Teklif sahibinin bir önceki yıla ait cirosu en az {tl} olmalıdır.',
        f'İstekli, son {g.TR_NUMBERS[w]} yıl içinde en az {g.TR_NUMBERS[n]} adet yazılım geliştirme projesini başarıyla tamamlamış olmalıdır.',
        f'Teklif verecek firmanın ISO 9001 Kalite Yönetim Sistemi belgesi bulunmalıdır.',
        f'Yüklenici, kişisel verileri yalnızca Türkiye\'de bulunan sunucularda saklamalıdır.',
        f'Teklifler en geç 15 Ocak 2027 saat 10:00\'a kadar EKAP üzerinden sunulmalıdır.',
    ]
    if t == 0:
        return texts[t], target('financial_turnover', 'company', 'mandatory', cond('turnover_average', 'ge', v, currency='TRY', window_years=3))
    if t == 1:
        return texts[t], target('financial_turnover', 'company', 'mandatory', cond('turnover_latest_year', 'ge', v, currency='TRY'))
    if t == 2:
        return texts[t], target('past_projects', 'company', 'mandatory', cond('similar_projects', 'ge', n, window_years=w, domain='software_development'))
    if t == 3:
        return texts[t], target('certification', 'company', 'mandatory', cond('certifications', 'contains', 'ISO 9001'))
    if t == 4:
        return texts[t], target('data_protection', 'contract', 'mandatory', cond('data_location', 'eq', 'TR'))
    return texts[t], target('other', 'company', 'mandatory', None)


def v2_award(r, t):
    p = r.choice([20, 30, 40, 50]); thr = r.choice([50, 60, 65, 70])
    texts = [
        f'Award criteria and weighting: quality of the proposed methodology {100 - p}%, price {p}%.',
        f'Tenders that do not reach {thr}% of the maximum quality score will be excluded from the price evaluation.',
        f'A minimum of {thr} points out of 100 for technical quality is required to proceed to the financial evaluation.',
        f'The lowest price will be weighted at {p}% of the final score.',
    ]
    if t in (1, 2):
        return texts[t], target('award_criterion', 'contract', 'mandatory', None)
    return texts[t], target('award_criterion', 'contract', 'optional', None)


EXTRA = {'v2_equivalent': (v2_equivalent, 8), 'v2_staff_equivalent': (v2_staff_equivalent, 4),
         'v2_mandatory_alternatives': (v2_mandatory_alternatives, 6), 'v2_turkish': (v2_turkish, 6), 'v2_award': (v2_award, 4)}


def build_v2(seed=11, per_template=6):
    base = g.build()
    held_out = {re.sub(r'\W+', '', r['messages'][1]['content'].split('\n', 1)[-1].lower()) for s in ('valid', 'test_synthetic') for r in base[s]}
    r = random.Random(seed)
    g_state = g.R.getstate()
    g.R.seed(seed + 1)  # helpers in generate_synthetic (money formats, noise) use g.R
    extra, seen = [], set()
    try:
        for name, (fn, n) in EXTRA.items():
            for t in range(n):
                for _ in range(per_template):
                    text, tgt = fn(r, t)
                    text = g.pdf_noise(r.choice(g.PREFIXES) + text + r.choice(g.SUFFIXES))
                    key = re.sub(r'\W+', '', text.lower())
                    if key in seen or key in held_out:
                        continue
                    seen.add(key)
                    errs = validate_target(tgt)
                    if errs:
                        raise ValueError(f'{name}:{t}: {errs}')
                    extra.append({'messages': messages(text, tgt),
                                  'metadata': {'origin': 'synthetic_template', 'family': name, 'template': f'{name}:{t}', 'seed': seed, 'version': 2}})
    finally:
        g.R.setstate(g_state)
    train = base['train'] + extra
    r.shuffle(train)
    return train, extra


if __name__ == '__main__':
    train, extra = build_v2()
    out = ROOT / 'data/finetune/train_v2.jsonl'
    out.write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in train), encoding='utf-8')
    print('train_v2', len(train), 'added', len(extra))
