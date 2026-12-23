"""Independent evidence checks for unreviewed draft candidates. Never approves."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.schema import validate_target


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).replace('\u00ad', '').split()).casefold()


def audit(rows):
    from pypdf import PdfReader
    cache, results = {}, []
    for row in rows:
        flags = []
        path = Path(row['document_path'])
        if path not in cache:
            if not path.is_file():
                cache[path] = (None, None)
            else:
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                cache[path] = (digest, [p.extract_text() or '' for p in PdfReader(path).pages])
        digest, pages = cache[path]
        if digest != row.get('sha256'):
            flags.append('hash_mismatch_or_missing')
        page = row.get('page')
        if not pages or not isinstance(page, int) or not 1 <= page <= len(pages):
            flags.append('invalid_page')
        elif not normalize(row.get('excerpt', '')) or normalize(row['excerpt']) not in normalize(pages[page-1]):
            flags.append('excerpt_not_exact_after_normalization')
        candidate = row.get('candidate')
        if not isinstance(candidate, dict) or validate_target(candidate):
            flags.append('invalid_schema')
        expr = (candidate or {}).get('expression')
        if expr is None:
            flags.append('unresolved_expression')
        elif isinstance(expr, dict) and 'value' in expr:
            value = expr['value']
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                numbers = {s.replace(',', '') for s in re.findall(r'\d[\d,]*(?:\.\d+)?', row['excerpt'])}
                if str(value) not in numbers and f'{value:g}' not in numbers:
                    flags.append('numeric_value_requires_review')
        else:
            flags.append('nested_logic_requires_review')
        if row.get('rights') in (None, 'unknown'):
            flags.append('rights_unknown')
        flags.append('human_semantic_review_required')
        results.append({'id': row['id'], 'flags': flags})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.input.read_text(encoding='utf-8').splitlines() if line.strip()]
    result = audit(rows)
    with args.output.open('x', encoding='utf-8') as out:
        json.dump({'scope': 'Automated evidence checks only; no approval', 'rows': result}, out, indent=2)
    from collections import Counter
    print(len(result), dict(Counter(flag for r in result for flag in r['flags'])))


if __name__ == '__main__':
    main()
