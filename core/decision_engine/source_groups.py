"""Group repeated source excerpts without changing stored review records."""
import json

from core.decision_engine.source_proposals import proposal_for


def _expression_key(row):
    return json.dumps(row.get('expression'), sort_keys=True, ensure_ascii=False, default=str)


def group_source_rows(requirements):
    """Collapse identical source locations and flag conflicting interpretations."""
    groups = {}
    for index, raw in enumerate(requirements):
        row = dict(raw)
        text = ' '.join(str(row.get('original_text') or '').split()).casefold()
        source = (row.get('procedure_id'), row.get('lot_id') or '',
                  row.get('document_id'), row.get('page'), text, row.get('version'))
        # Rows without a full source location cannot safely be equated.
        key = source if all((source[0], source[2], source[3], source[4])) else ('unlinked', index)
        groups.setdefault(key, []).append(row)

    output = []
    for rows in groups.values():
        representative = min(rows, key=lambda r: (
            r.get('verification_status') != 'human_verified', str(r.get('id') or '')))
        item = dict(representative)
        if len(rows) > 1:
            item['source_row_ids'] = sorted(str(r.get('id') or '') for r in rows)
            if len({_expression_key(r) for r in rows}) > 1:
                item['source_conflict'] = True
                item['source_variants'] = [
                    {'id': r.get('id'), 'expression': r.get('expression'),
                     'verification_status': r.get('verification_status')} for r in rows
                ]
        proposal = proposal_for(item)
        if proposal:
            item['source_proposal'] = proposal
        output.append(item)
    return output
