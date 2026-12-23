"""Audit public source manifests and propose procedure splits without approving data."""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHINGLE_SIZE = 5
MIN_SHARED = 8
CONTAINMENT = 0.8


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def normalized(text):
    return ' '.join(re.findall(r'\w+', text.casefold(), flags=re.UNICODE))


def shingles(text):
    words = normalized(text).split()
    return {tuple(words[i:i + SHINGLE_SIZE]) for i in range(len(words) - SHINGLE_SIZE + 1)}


def similar(a, b):
    shared = len(a & b)
    return shared >= MIN_SHARED and shared / min(len(a), len(b)) >= CONTAINMENT


def canonical_id(value):
    return ' '.join(value.casefold().split()) if isinstance(value, str) else ''


def development_record(row):
    """Support both historical JSONL formats without treating duplicates as new cases."""
    if 'metadata' in row:
        meta = row['metadata']
        text = next(m['content'] for m in row['messages'] if m['role'] == 'user')
        return meta, text.removeprefix('Excerpt:\n')
    return row, row['text']


class Groups:
    def __init__(self, n):
        self.parent = list(range(n))

    def find(self, i):
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def join(self, a, b):
        a, b = self.find(a), self.find(b)
        self.parent[max(a, b)] = min(a, b)


def audit(manifest, development, manifest_dir, read_pages, source_hashes=None, historical=()):
    """Return metadata-only proposals. read_pages(path) returns all PDF page texts."""
    groups = Groups(len(manifest))
    reasons = [set() for _ in manifest]
    proc_seen, hash_seen, doc_seen = {}, {}, {}
    raw_dev_records = [development_record(r) for r in development]
    # Older exports repeat cases in a second format. Retain differing text
    # even when an ID is reused so a conflict cannot hide leakage.
    dev_records = list({(canonical_id(m.get('id')), canonical_id(m.get('procedure')),
                         canonical_id(m.get('document')), normalized(t)): (m, t)
                        for m, t in raw_dev_records}.values())
    dev_proc = {canonical_id(m.get('procedure')) for m, _ in dev_records} - {''}
    dev_doc = {canonical_id(m.get('document')) for m, _ in dev_records} - {''}
    dev_sha = {sha for doc, sha in (source_hashes or {}).items() if canonical_id(doc) in dev_doc}
    legacy_sha = set((source_hashes or {}).values())
    dev_text = [text for _, text in dev_records]
    dev_exact = {normalized(t) for t in dev_text if normalized(t)}
    dev_grams = [shingles(t) for t in dev_text]
    history_proc = {canonical_id(r.get('metadata', {}).get('procedure')) for r in historical} - {''}
    history_text = [next(m['content'] for m in r['messages'] if m['role'] == 'user')
                    .removeprefix('Excerpt:\n') for r in historical]
    history_exact = {normalized(t) for t in history_text if normalized(t)}
    history_grams = [shingles(t) for t in history_text]
    history_index = defaultdict(list)
    for j, grams in enumerate(history_grams):
        for gram in grams:
            history_index[gram].append(j)
    page_grams, inverted = [], defaultdict(list)
    duplicate_pairs = set()
    for i, row in enumerate(manifest):
        proc, doc, sha = row.get('procedure'), row.get('document'), row.get('sha256')
        if not isinstance(proc, str) or not proc.strip():
            reasons[i].add('unknown_procedure')
        if not isinstance(doc, str) or not doc.strip():
            reasons[i].add('missing_document')
        if canonical_id(proc) in dev_proc or canonical_id(doc) in dev_doc or sha in dev_sha:
            reasons[i].add('development_provenance')
        if sha in legacy_sha:
            reasons[i].add('legacy_source_exposure')
        if canonical_id(proc) in history_proc:
            reasons[i].add('historical_procedure')
        if row.get('language') != 'en':
            reasons[i].add('unconfirmed_english')
        if row.get('rights') != 'public_research':
            reasons[i].add('unconfirmed_rights')
        if not isinstance(row.get('source_url'), str) or not row['source_url'].startswith('https://'):
            reasons[i].add('missing_https_source')
        if row.get('review_status') != 'unreviewed':
            reasons[i].add('unexpected_review_status')
        for key, index in ((canonical_id(proc), proc_seen), (canonical_id(doc), doc_seen), (sha, hash_seen)):
            if isinstance(key, str) and key:
                if key in index:
                    groups.join(i, index[key])
                else:
                    index[key] = i
        path = Path(row.get('local_path') or '')
        if not path.is_absolute():
            path = manifest_dir / path
        if not path.is_file() or not isinstance(sha, str) or digest(path) != sha:
            reasons[i].add('missing_or_mismatched_pdf')
            continue
        try:
            pages = read_pages(path)
        except Exception:
            reasons[i].add('unreadable_pdf')
            continue
        selected = row.get('evidence_pages')
        if not isinstance(selected, list) or not selected:
            reasons[i].add('missing_evidence_pages')
            continue
        for p in selected:
            if type(p) is not int or p < 1 or p > len(pages):
                reasons[i].add('invalid_page')
                continue
            text = pages[p - 1]
            norm, grams = normalized(text), shingles(text)
            if not norm:
                reasons[i].add('empty_page')
                continue
            if norm in dev_exact or any(similar(grams, d) for d in dev_grams):
                reasons[i].add('development_text_overlap')
            history_candidates = {j for g in grams for j in history_index.get(g, ())}
            if norm in history_exact or any(similar(grams, history_grams[j]) for j in history_candidates):
                reasons[i].add('historical_text_overlap')
            candidates = {j for g in grams for j in inverted.get(g, ())}
            for j in candidates:
                other_i, other_p, other_grams = page_grams[j]
                if other_i != i and similar(grams, other_grams):
                    groups.join(i, other_i)
                    duplicate_pairs.add(tuple(sorted(((i, p), (other_i, other_p)))))
            idx = len(page_grams)
            page_grams.append((i, p, grams))
            for g in grams:
                inverted[g].append(idx)

    members = defaultdict(list)
    for i in range(len(manifest)):
        members[groups.find(i)].append(i)
    eligible = []
    tentative = []
    group_info = {}
    for indices in members.values():
        group_key = '|'.join(sorted({str(manifest[i].get('sha256') or
                                        manifest[i].get('document') or f'unknown:{i}') for i in indices}))
        group_id = hashlib.sha256(group_key.encode()).hexdigest()
        blocked = sorted(set().union(*(reasons[i] for i in indices)))
        group_info[group_id] = {'indices': indices, 'reasons': blocked}
        if not blocked:
            eligible.append(group_id)
        if not (set(blocked) - {'unconfirmed_rights'}):
            tentative.append(group_id)
    # Rank group hashes reproducibly. Small corpora may not support three splits.
    eligible.sort(key=lambda g: hashlib.sha256(('v6-split-42:' + g).encode()).hexdigest())
    n = len(eligible)
    n_valid = max(1, round(n * 0.15)) if n >= 3 else 0
    n_test = max(1, round(n * 0.15)) if n >= 3 else 0
    assignment = {g: ('test_proposed' if k < n_test else
                      'valid_proposed' if k < n_test + n_valid else 'train_proposed')
                  for k, g in enumerate(eligible)}
    # A rights-pending group may receive a planning partition while remaining
    # quarantined. This never permits training or redistribution.
    tentative.sort(key=lambda g: hashlib.sha256(('v6-split-42:' + g).encode()).hexdigest())
    n = len(tentative)
    n_valid = max(1, round(n * 0.15)) if n >= 3 else 0
    n_test = max(1, round(n * 0.15)) if n >= 3 else 0
    planning = {g: ('test' if k < n_test else 'valid' if k < n_test + n_valid else 'train')
                for k, g in enumerate(tentative)}
    results = []
    for gid, group in sorted(group_info.items()):
        for i in group['indices']:
            row = manifest[i]
            results.append({
                'document': row.get('document'), 'procedure': row.get('procedure'),
                'sha256': row.get('sha256'), 'source_url': row.get('source_url'),
                'evidence_pages': row.get('evidence_pages'), 'group': gid,
                'lot': row.get('lot'), 'version': row.get('version'),
                'language': row.get('language'), 'rights': row.get('rights'),
                'procedure_basis': row.get('procedure_basis'), 'rights_note': row.get('rights_note'),
                'proposal': assignment.get(gid, 'quarantine'),
                'tentative_partition': planning.get(gid),
                'group_reasons': group['reasons'], 'record_reasons': sorted(reasons[i]),
                'review_status': row.get('review_status'), 'training_approved': False,
            })
    return {'documents': results, 'near_duplicate_page_pairs': len(duplicate_pairs),
            'unique_pdf_hashes': len({r.get('sha256') for r in manifest if r.get('sha256')}),
            'development_count': len(dev_records), 'development_input_count': len(development),
            'historical_count': len(historical),
            'eligible_group_count': len(eligible), 'tentative_group_count': len(tentative),
            'thresholds': {'shingle_words': SHINGLE_SIZE, 'minimum_shared': MIN_SHARED,
                           'containment': CONTAINMENT},
            'note': 'Proposals only. No human review or training approval is established.'}


def pdf_pages(path):
    from pypdf import PdfReader
    return [p.extract_text() or '' for p in PdfReader(path).pages]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--development', type=Path, action='append')
    parser.add_argument('--historical', type=Path, action='append')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    paths = args.development or [ROOT / 'data/finetune/test_real.jsonl',
                                 ROOT / 'data/finetune/test_real_extra.jsonl']
    dev = [row for path in paths for row in read_jsonl(path)]
    historical_paths = args.historical or [ROOT / 'data/finetune/v4' / (s + '.jsonl')
                                           for s in ('train', 'valid', 'test_synthetic')]
    historical = [row for path in historical_paths for row in read_jsonl(path)]
    sources = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
    source_hashes = {Path(r['path']).stem: r['sha256'] for r in sources}
    report = audit(read_jsonl(args.manifest), dev, args.manifest.resolve().parent, pdf_pages,
                   source_hashes, historical)
    with args.out.open('x', encoding='utf-8') as out:
        json.dump(report, out, ensure_ascii=False, indent=2)
    print(f"{len(report['documents'])} documents, {report['eligible_group_count']} proposed groups")


if __name__ == '__main__':
    main()
