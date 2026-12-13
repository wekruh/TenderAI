"""Record a human reviewer's decisions on evaluation cases and real fine-tuning labels.

The decisions come from a CSV that a named team member filled in (see data/reviews/):
    set,id,decision,reviewer,reviewed_at,note
set is eval_case or real_label; decision is correct, needs_fix or unsure.

Only `correct` marks a record human_verified. `needs_fix` and `unsure` keep it a draft
and store the note. The reviewer must already be in data/eval/reviewers.json; this
script never adds reviewers itself.

    python scripts/apply_reviews.py data/reviews/2026-12-13_review.csv
    python finetune/real_test.py   # regenerates data/finetune/test_real.jsonl
"""
import argparse
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
EVAL = ROOT / 'data/eval/eval_cases.jsonl'
EXTRA = ROOT / 'data/finetune/test_real_extra.jsonl'
REAL_PY = ROOT / 'finetune/real_test.py'
REVIEWERS = ROOT / 'data/eval/reviewers.json'
DECISIONS = {'correct', 'needs_fix', 'unsure'}


def reviewed(review, row):
    review = dict(review or {})
    review['notes'] = row['note'] or review.get('notes') or ''
    if row['decision'] == 'correct':
        review.update(status='human_verified', reviewer=row['reviewer'], reviewed_at=row['reviewed_at'])
    return review


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', type=pathlib.Path)
    args = parser.parse_args()
    rows = list(csv.DictReader(args.csv.open(encoding='utf-8')))
    allowed = {n.strip().casefold() for n in json.loads(REVIEWERS.read_text(encoding='utf-8'))['reviewers']}
    for r in rows:
        if r['decision'] not in DECISIONS:
            sys.exit(f"{r['id']}: unknown decision {r['decision']!r}")
        if r['reviewer'].strip().casefold() not in allowed:
            sys.exit(f"{r['id']}: reviewer {r['reviewer']!r} is not in {REVIEWERS.relative_to(ROOT)}")
    by_set = {s: {r['id']: r for r in rows if r['set'] == s} for s in ('eval_case', 'real_label')}

    cases = [json.loads(l) for l in EVAL.read_text(encoding='utf-8').splitlines() if l.strip()]
    for c in cases:
        if c['id'] in by_set['eval_case']:
            c['review'] = reviewed(c['review'], by_set['eval_case'].pop(c['id']))
    EVAL.write_text(''.join(json.dumps(c, ensure_ascii=False) + '\n' for c in cases), encoding='utf-8')

    extra = [json.loads(l) for l in EXTRA.read_text(encoding='utf-8').splitlines() if l.strip()]
    for ex in extra:
        if ex['id'] in by_set['real_label']:
            ex['review'] = reviewed(ex.get('review'), by_set['real_label'].pop(ex['id']))
    EXTRA.write_text(''.join(json.dumps(e, ensure_ascii=False) + '\n' for e in extra), encoding='utf-8')

    # The first four real labels live in finetune/real_test.py (REAL); give each its own review entry.
    source = REAL_PY.read_text(encoding='utf-8')
    for label_id, row in list(by_set['real_label'].items()):
        pattern = re.compile(r"(\{'id': '" + re.escape(label_id) + r"',)")
        if not pattern.search(source):
            continue
        review = reviewed({'status': 'draft', 'drafted_by': 'Claude (AI assistant), 2026-12-08', 'reviewer': None}, row)
        source = pattern.sub(lambda m: m.group(1) + ' \'review\': ' + repr(review) + ',', source, count=1)
        by_set['real_label'].pop(label_id)
    REAL_PY.write_text(source, encoding='utf-8')

    missing = [i for s in by_set.values() for i in s]
    if missing:
        sys.exit(f'ids not found: {missing}')
    print('applied', len(rows), 'decisions;', sum(r['decision'] == 'correct' for r in rows), 'marked human_verified')


if __name__ == '__main__':
    main()
