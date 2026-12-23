"""Frozen train-only retrieval for adaptive F prompts. CPU and offline only."""
import hashlib
import json
import re
import unicodedata


def digest_text(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def canonical_digest(path):
    return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def input_text(row):
    return next(m['content'] for m in row['messages'] if m['role'] == 'user')


def tokens(text):
    return re.findall(r'\w+', unicodedata.normalize('NFKC', text).casefold())


def shingles(text):
    words = tokens(text)
    return {tuple(words[i:i+5]) for i in range(max(0, len(words)-4))}


def overlaps(a, b):
    shared = len(a & b)
    return shared >= 8 and shared / min(len(a), len(b)) >= .8


def select(query, train, similarities, train_shingles, k=2):
    """Stable ranking, excluding exact/near copies and repeated templates."""
    q = shingles(query)
    chosen, templates, texts = [], set(), set()
    qnorm = tuple(tokens(query))
    for i in sorted(range(len(train)), key=lambda i: (-float(similarities[i]), i)):
        text = input_text(train[i])
        norm = tuple(tokens(text))
        template = train[i].get('metadata', {}).get('template')
        if norm == qnorm or norm in texts or (template and template in templates) or overlaps(q, train_shingles[i]):
            continue
        if any(overlaps(train_shingles[i], train_shingles[j]) for j in chosen):
            continue
        chosen.append(i)
        texts.add(norm)
        if template:
            templates.add(template)
        if len(chosen) == k:
            break
    return chosen
