"""Compare frozen predictions with partial proposals, without claiming gold accuracy."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TYPE_MAP = {
    'turnover': 'financial_turnover', 'financial_stability': 'financial_ratio',
    'financial_statement': 'financial_turnover', 'similar_projects': 'past_projects',
    'relevant_experience': 'past_projects', 'staff_count': 'team_composition',
    'staff_experience': 'staff_experience', 'staff_language': 'staff_language',
    'team_composition': 'team_composition', 'legal_capacity': 'legal_status',
    'entity_form': 'legal_status', 'conflict_of_interest': 'legal_status',
    'declaration': 'legal_status', 'references': 'past_projects',
    'security_requirement': 'security_clearance', 'stakeholder_engagement': 'staff_experience',
}


def load_rows(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8-sig').splitlines() if line.strip()]


def compare(proposals, predictions):
    from finetune.schema import parse_output, validate_target
    pred = {row['id']: row for row in predictions}
    ids = [row['id'] for row in proposals]
    if len(pred) != len(predictions) or len(set(ids)) != len(ids) or set(ids) != set(pred):
        raise ValueError('Duplicate or mismatched IDs')
    cases = []
    for row in proposals:
        parsed = parse_output(pred[row['id']]['raw_output']) or {}
        field = row['proposed']['field']
        cases.append({
            'id': row['id'], 'schema_valid': not bool(validate_target(parsed)),
            'type_agrees_heuristically': field in TYPE_MAP and parsed.get('type') == TYPE_MAP[field],
            'expression_present': parsed.get('expression') is not None,
        })
    return {'n': len(cases), 'schema_valid': sum(x['schema_valid'] for x in cases),
            'heuristic_type_agreement': sum(x['type_agrees_heuristically'] for x in cases),
            'expression_present': sum(x['expression_present'] for x in cases), 'cases': cases,
            'warning': 'Partial proposals and heuristic type mapping do not establish accuracy.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('proposals', 'predictions', 'output'):
        p.add_argument('--' + name, required=True, type=Path)
    args = p.parse_args()
    result = compare(load_rows(args.proposals), load_rows(args.predictions))
    with args.output.open('x', encoding='utf8') as out:
        json.dump(result, out, indent=2, ensure_ascii=False)


if __name__ == '__main__':
    main()
