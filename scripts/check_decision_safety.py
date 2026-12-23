"""Read-only smoke checks against the local TenderAI requirement database."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.flow_page import _requirements
from core.decision_engine.validated import assess_requirement
from core.growth.compare import compare_growth


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--db', type=Path, default=Path('data/processed/tenderai.sqlite'))
    args = parser.parse_args()
    connection = sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)
    connection.row_factory = sqlite3.Row
    try:
        ids = [row[0] for row in connection.execute(
            'select distinct procedure_id from requirements where procedure_id is not null')]
        rows = [row for pid in ids for row in _requirements(connection, pid)]
        print('Stored rows:', connection.execute('select count(*) from requirements').fetchone()[0])
        print('Grouped rows:', len(rows))
        print('Conflicting groups:', sum(bool(row.get('source_conflict')) for row in rows))
        print('Review statuses:', [tuple(row) for row in connection.execute(
            'select verification_status,count(*) from requirements group by verification_status')])
        cases = [
            ('draft:hpc_sv1', {'data_location': {'value': 'EU'}}),
            ('draft:euspa_t6', {'similar_projects': {'value': 3}}),
            ('draft:hpc_p2', {'staff_count': {'value': 2}, 'experience_years': {'value': 3}}),
        ]
        failures = []
        for identifier, facts in cases:
            row = next((r for r in rows if identifier in r.get('source_row_ids', [r['id']])), None)
            if row is None:
                failures.append(f'{identifier}: source row missing')
                continue
            result = assess_requirement(row, facts)
            print(identifier, json.dumps(result, ensure_ascii=False))
            if result['status'] != 'unknown':
                failures.append(f'{identifier}: expected unknown for the stored unverified record')
        result = compare_growth(rows, {}, [{'name': 'smoke', 'changes': {
            'turnover_average': {'value': 800000, 'currency': 'EUR', 'window_years': 2}}}])
        newly_met = len(result['deltas']['smoke']['criteria_newly_met'])
        print('Newly met:', newly_met)
        if all(r.get('verification_status') != 'human_verified' for r in rows) and newly_met:
            failures.append('Unreviewed criteria counted as newly met')
        if failures:
            raise SystemExit('\n'.join(failures))
    finally:
        connection.close()


if __name__ == '__main__':
    main()
