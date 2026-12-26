"""Public notice metadata for the three presentation procedures."""
import json
from pathlib import Path

CATALOG = Path(__file__).with_name('demo_notice_metadata.json')


def seed_demo_notices(conn):
    """Keep the sourced catalog separate from the collected TED sample."""
    records = json.loads(CATALOG.read_text(encoding='utf-8'))
    for record in records:
        procedure_id = record['procedure_id']
        conn.execute('insert or ignore into procedures(id) values (?)', (procedure_id,))
        conn.execute('''insert into demo_notice_metadata(procedure_id,metadata_json) values (?,?)
                        on conflict(procedure_id) do update set metadata_json=excluded.metadata_json''',
                     (procedure_id, json.dumps(record, ensure_ascii=False)))


def demo_notice_metadata(conn):
    return {row['procedure_id']: json.loads(row['metadata_json']) for row in conn.execute(
        'select procedure_id,metadata_json from demo_notice_metadata')}
