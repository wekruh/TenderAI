"""Reserve five procedure-distinct PDFs for future independent evaluation."""
import argparse
import hashlib
import json
from pathlib import Path
import re

SELECTED = ('EUSPA-OP-18-26.pdf', 'EDA-ESI-OP-101.pdf', 'extra-1.pdf',
            'extra-2.pdf', '26.RTI.OP.102.pdf')


def normalize_procedure(value):
    return re.sub(r'[^a-z0-9]', '', value.lower())


def reserve(inventory, sources):
    entries = {r['local_file']: r for r in inventory}
    selected, hashes, procedures = [], set(), set()
    for name in SELECTED:
        r = entries[name]
        digest = hashlib.sha256((sources / name).read_bytes()).hexdigest()
        procedure = normalize_procedure(r['procedure_hint'])
        if digest != r['sha256'] or r.get('known_procedure') is not False or r.get('duplicate_hash'):
            raise ValueError(f'Unverified or previously known source: {name}')
        if digest in hashes or procedure in procedures:
            raise ValueError('Duplicate source or procedure')
        hashes.add(digest)
        procedures.add(procedure)
        selected.append({'file': name, 'procedure': r['procedure_hint'], 'sha256': digest,
                         'url': r['final_url'], 'pages': r['pages'],
                         'split': 'reserved_test', 'rights': 'unverified',
                         'human_reviewed': False, 'training_eligible': False})
    return selected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('inventory', 'sources', 'out'):
        p.add_argument('--' + key, type=Path, required=True)
    a = p.parse_args()
    selected = reserve(json.loads(a.inventory.read_text(encoding='utf8')), a.sources)
    with a.out.open('x', encoding='utf8') as f:
        json.dump(selected, f, indent=2)


if __name__ == '__main__':
    main()
