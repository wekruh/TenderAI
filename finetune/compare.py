"""Build a markdown comparison table from <results>/<tag>/metrics.json files.

Usage: python finetune/compare.py results/finetune [--tags base,finetuned]
"""
import json
import pathlib
import sys

ROWS = [('json_valid', 'JSON valid'), ('schema_valid', 'Schema valid'), ('type', 'Type accuracy'), ('scope', 'Scope accuracy'),
        ('mandatory', 'Mandatory accuracy'), ('null_correct', 'Null/condition decision'), ('logic_correct', 'AND/OR structure'),
        ('field_f1', 'Field F1'), ('core_f1', 'Core condition F1 (field+op+value)'), ('atom_precision', 'Condition precision'),
        ('atom_recall', 'Condition recall'), ('atom_f1', 'Condition F1 (with qualifiers)'), ('exact', 'Exact match'), ('seconds_per_example', 'Seconds / example')]


def table(results, tags):
    metrics = {t: json.loads((results / t / 'metrics.json').read_text()) for t in tags}
    splits = sorted({s for m in metrics.values() for s in m['splits']}, key=lambda s: (s != 'test_real', s))
    lines = []
    for split in splits:
        n = next(m['splits'][split]['n'] for m in metrics.values() if split in m['splits'])
        lines += [f'### {split} (n={n})', '', '| Metric | ' + ' | '.join(tags) + (' | Δ |' if len(tags) == 2 else ' |'),
                  '|---|' + '---:|' * (len(tags) + (len(tags) == 2))]
        for key, label in ROWS:
            vals = [metrics[t]['splits'].get(split, {}).get(key) for t in tags]
            cells = ['–' if v is None else f'{v:.3f}' for v in vals]
            if len(tags) == 2 and None not in vals:
                cells.append(f'{vals[1] - vals[0]:+.3f}')
            lines.append(f'| {label} | ' + ' | '.join(cells) + ' |')
        lines.append('')
    return '\n'.join(lines)


if __name__ == '__main__':
    results = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else 'results/finetune')
    tags = sys.argv[sys.argv.index('--tags') + 1].split(',') if '--tags' in sys.argv else ['base', 'finetuned']
    md = table(results, tags)
    (results / 'comparison.md').write_text(md)
    print(md)
