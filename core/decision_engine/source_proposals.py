"""Source-bound technical proposals. These never constitute human review."""
import hashlib
import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _proposals():
    path = Path(__file__).with_name('source_proposals.json')
    return json.loads(path.read_text(encoding='utf-8'))


def proposal_for(row):
    text = ' '.join(str(row.get('original_text') or '').split()).casefold()
    digest = hashlib.sha256(text.encode()).hexdigest()
    for proposal in _proposals():
        if (proposal['source_row_id'] in row.get('source_row_ids', [row.get('id')])
                and proposal['procedure_id'] == row.get('procedure_id')
                and proposal['document_id'] == row.get('document_id')
                and proposal['page'] == row.get('page')
                and proposal.get('lot_id') == row.get('lot_id')
                and proposal.get('version') == row.get('version')
                and proposal['text_sha256'] == digest):
            return dict(proposal)
    return None
