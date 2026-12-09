"""Validate data/eval/eval_cases.jsonl. Exit code 1 on errors.

Usage: python scripts/validate_eval.py [--no-pdf] [--strict]
  --no-pdf  skip quote-on-page checks even when PDFs exist
  --strict  also fail when fewer than 20 cases are human-verified
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.evaluation.cases import load, validate


def main(argv):
    errors, warnings, report = validate(load(), check_pdfs='--no-pdf' not in argv)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    for w in warnings:
        print('WARNING:', w)
    for e in errors:
        print('ERROR:', e)
    verified = report['by_review_status'].get('human_verified', 0)
    if errors or ('--strict' in argv and verified < 20):
        return 1
    print('OK (structure valid; see warnings for review status)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
