"""Few-shot prompting baseline: the base model with worked examples in the prompt, no training.

The examples come from the training file only. Selected shots are family-disjoint from held-out data.
Selection is deterministic: the same inputs always give
the same examples, in the same order, for every test input.
"""
import json
import random
import re

TURKISH = re.compile(r'\b(en az|olmalıdır|sahip olmalı|istekli|yüklenici|veya|son \w+ yıl)', re.IGNORECASE)


def _target(row):
    return json.loads(row['messages'][-1]['content'])


def _excerpt(row):
    return row['messages'][1]['content']


def _family(row):
    metadata = row.get('metadata', {})
    if metadata.get('family'):
        return metadata['family']
    template = metadata.get('template')
    return template.rsplit(':', 1)[0] if template else None


# Behaviours the error analysis showed the model needs to see at least once, in order of priority.
WANTED = [
    ('or', lambda r, t: (t.get('expression') or {}).get('op') == 'or'),
    ('turkish', lambda r, t: bool(TURKISH.search(_excerpt(r)))),
    ('null', lambda r, t: t.get('expression') is None),
    ('optional', lambda r, t: t.get('mandatory') == 'optional'),
    ('and', lambda r, t: (t.get('expression') or {}).get('op') == 'and'),
]


def pick_shots(rows, k, seed=0, max_chars=600, excluded_families=()):
    """Pick k training rows: first one per behaviour in WANTED, then one per still-unseen type.

    Short excerpts only (max_chars), so the prompt stays a manageable length.
    """
    return select_shots(rows, k, seed, max_chars, excluded_families)[0]


def select_shots(rows, k, seed=0, max_chars=600, excluded_families=()):
    """Select eligible shots and report coverage goals unavailable without family leakage."""
    if k <= 0:
        return [], []
    excluded_families = set(excluded_families)
    pool = [r for r in rows if len(_excerpt(r)) <= max_chars and _family(r) not in excluded_families]
    random.Random(seed).shuffle(pool)
    chosen, templates = [], set()

    def take(row):
        chosen.append(row)
        templates.add(row.get('metadata', {}).get('template'))

    for name, wanted in WANTED:
        if len(chosen) >= k:
            break
        for r in pool:
            if r not in chosen and r.get('metadata', {}).get('template') not in templates and wanted(r, _target(r)):
                take(r)
                break
    types = {_target(r)['type'] for r in chosen}
    for r in pool:
        if len(chosen) >= k:
            break
        t = _target(r)['type']
        if r not in chosen and t not in types and r.get('metadata', {}).get('template') not in templates:
            take(r)
            types.add(t)
    for r in pool:  # fewer types than k: fill with any unused rows
        if len(chosen) >= k:
            break
        if r not in chosen:
            take(r)
    skipped = [name for name, wanted in WANTED
               if not any(wanted(r, _target(r)) for r in chosen)]
    return chosen, skipped


def with_shots(messages, shots):
    """Insert the examples as earlier user/assistant turns between the system prompt and the question."""
    turns = []
    for s in shots:
        turns += [{'role': 'user', 'content': s['messages'][1]['content']},
                  {'role': 'assistant', 'content': s['messages'][-1]['content']}]
    return [messages[0], *turns, *messages[1:]]


def describe(shots):
    return [{'template': s.get('metadata', {}).get('template'), 'type': _target(s)['type'],
             'excerpt': _excerpt(s)[:120]} for s in shots]
