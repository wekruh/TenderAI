"""Review local UK OCDS criteria over loopback without exporting training data."""
import argparse
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from finetune.schema import validate_target
from scripts.local_review_ui import ROOT, ReviewStore, local_path, make_server, resource_check
from scripts.uk_review_simple import load_translations

DISPOSITIONS = ('complete_candidate', 'partial', 'ambiguous', 'unsupported')
ARCHIVE = re.compile(r'https://data\.open-contracting\.org/en/publication/41/download\?name=202[1-5]\.jsonl\.gz\Z')
LICENSE = 'http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/'


def read_rows(path):
    return [json.loads(line) for line in local_path(path).read_text(encoding='utf8').splitlines() if line.strip()]


def validate_source(row):
    s = row.get('source')
    if not isinstance(s, dict) or not isinstance(row.get('text'), str) or not row['text'].strip():
        raise ValueError('Missing source text or metadata')
    ocid = s.get('ocid', '')
    if not isinstance(ocid, str) or not re.fullmatch(r'ocds-h6vhtk-[A-Za-z0-9]+', ocid):
        raise ValueError('Invalid UK OCID')
    expected = hashlib.sha256((ocid + '\n' + row['text']).encode()).hexdigest()
    if row.get('id') != expected:
        raise ValueError('Source ID mismatch')
    if (not ARCHIVE.fullmatch(s.get('archive_url', '')) or s.get('license') != LICENSE
            or s.get('archive_registry') != 'https://data.open-contracting.org/en/publication/41'
            or type(s.get('archive_line')) is not int or s['archive_line'] < 1
            or not re.fullmatch(r'[0-9a-f]{64}', s.get('compiled_record_sha256', ''))
            or not re.fullmatch(r'/tender/selectionCriteria/criteria/\d+/description', s.get('json_pointer', ''))
            or not s.get('release_id') or not s.get('release_date')):
        raise ValueError('Invalid archive provenance')
    url = urlsplit(s.get('record_url', ''))
    if (url.scheme != 'https' or url.netloc != 'www.find-tender.service.gov.uk'
            or url.path != '/api/1.0/ocdsReleasePackages' or url.query != 'ocid=' + ocid or url.fragment):
        raise ValueError('Invalid source record URL')


def validate_review(value, text, status):
    if not isinstance(value, dict) or set(value) != {'disposition', 'targets'}:
        raise ValueError('Review must contain disposition and targets')
    if value['disposition'] not in DISPOSITIONS or not isinstance(value['targets'], list):
        raise ValueError('Invalid disposition or targets')
    for entry in value['targets']:
        if not isinstance(entry, dict) or set(entry) != {'target', 'evidence'}:
            raise ValueError('Each target needs evidence')
        evidence = entry['evidence']
        if not isinstance(evidence, str) or not evidence.strip() or evidence not in text:
            raise ValueError('Evidence must be an exact source excerpt')
        errors = validate_target(entry['target'])
        if errors or entry['target'].get('expression') is None:
            raise ValueError('Invalid target: ' + '; '.join(errors or ['missing expression']))
    if value['disposition'] == 'complete_candidate' and not value['targets']:
        raise ValueError('A complete candidate requires at least one target')
    if status == 'approved' and value['disposition'] != 'complete_candidate':
        raise ValueError('Only complete candidates may be approved')


def load_uk_candidates(manifest, suggestions=None):
    rows = {}
    for row in read_rows(manifest):
        if set(row) != {'id', 'text', 'source'}:
            raise ValueError('Manifest must be source-only')
        validate_source(row)
        ident = row['id']
        if ident in rows:
            raise ValueError('Duplicate source ID')
        candidate = {'disposition': 'ambiguous', 'targets': []}
        fingerprint = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        rows[ident] = dict(_kind='uk', uk_source=row['source'], excerpt=row['text'], candidate=candidate,
                           _fingerprint=fingerprint)
    if not rows:
        raise ValueError('No UK sources')
    if suggestions:
        seen = set()
        for suggestion in read_rows(suggestions):
            ident = suggestion.get('id')
            if (ident not in rows or ident in seen or suggestion.get('human_reviewed') is not False
                    or suggestion.get('training_approved') is not False
                    or suggestion.get('source') != rows[ident]['uk_source']):
                raise ValueError('Suggestion source or review state mismatch')
            seen.add(ident)
            candidate = {k: suggestion[k] for k in ('disposition', 'targets')}
            validate_review(candidate, rows[ident]['excerpt'], 'edited')
            rows[ident]['candidate'] = candidate
            rows[ident]['draft_note'] = suggestion.get('notes', '')
    return rows


class UkReviewStore(ReviewStore):
    def __init__(self, path, rows):
        super().__init__(path)
        self.texts = {row['_fingerprint']: row['excerpt'] for row in rows.values()}
        with self.connect() as db:
            db.execute('''CREATE TABLE IF NOT EXISTS uk_feedback (
                id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, answer TEXT NOT NULL,
                note TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')

    def feedback(self):
        with self.connect() as db:
            records = db.execute('SELECT * FROM uk_feedback ORDER BY id').fetchall()
        return {r['fingerprint']: {'revision': r['id'], 'answer': r['answer'], 'note': r['note']}
                for r in records if r['fingerprint'] in self.texts}

    def save_feedback(self, fingerprint, answer, note, revision):
        if fingerprint not in self.texts or answer not in ('yes', 'no', 'unsure', 'edited'):
            raise ValueError('Geçersiz geri bildirim')
        if not isinstance(note, str) or len(note) > 10000 or (answer == 'edited' and not note.strip()):
            raise ValueError('Düzeltme metni gerekli veya çok uzun')
        if answer != 'edited':
            note = ''
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT id FROM uk_feedback WHERE fingerprint=? ORDER BY id DESC LIMIT 1',
                             (fingerprint,)).fetchone()
            if (old['id'] if old else 0) != revision:
                raise ValueError('Bu örnek başka bir sekmede değişti. Sayfayı yenileyin.')
            db.execute('INSERT INTO uk_feedback(fingerprint,answer,note) VALUES (?,?,?)',
                       (fingerprint, answer, note.strip()))

    def validate_candidate(self, candidate, status, fingerprint):
        try:
            value = json.loads(candidate)
        except (ValueError, TypeError) as exc:
            raise ValueError('Candidate must be valid JSON') from exc
        if fingerprint not in self.texts:
            raise ValueError('Unknown source fingerprint')
        validate_review(value, self.texts[fingerprint], status)


def main():
    home = Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'TenderAI-v7-data'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, default=home / 'uk-blind-review-155.jsonl')
    parser.add_argument('--suggestions', type=Path)
    parser.add_argument('--translations', type=Path, default=home / 'uk-review-translations-tr.jsonl')
    parser.add_argument('--db', type=Path, default=home / 'uk-human-reviews.sqlite')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    db = local_path(args.db)
    parent = db.parent
    while not parent.exists():
        parent = parent.parent
    resource_check(parent)
    rows = load_uk_candidates(args.manifest, args.suggestions)
    translations = load_translations(local_path(args.translations), rows)
    store = UkReviewStore(db, rows)
    with make_server(rows, store, args.port, translations=translations) as server:
        print(f'Local UK review: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
