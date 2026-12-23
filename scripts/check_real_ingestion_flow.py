"""Isolated real PDF ingestion and lexical retrieval diagnostic (CPU only)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from database.store import initialize
from core.ingestion.pipeline import ingest
from core.retrieval.search import Search


class EmptyDenseIndex:
    """Disable dense retrieval for this explicitly lexical-only diagnostic."""

    def count(self):
        return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((ROOT / 'docs/SOURCE_DOCUMENTS.json').read_text(encoding='utf-8'))
    cases = [json.loads(line) for line in
             (ROOT / 'data/eval/eval_cases.jsonl').read_text(encoding='utf-8').splitlines()]
    with tempfile.TemporaryDirectory(prefix='tenderai-ingestion-') as directory:
        db = initialize(Path(directory) / 'isolated.sqlite')
        try:
            documents = []
            for entry in manifest:
                path = ROOT / entry['path']
                if hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                    raise ValueError(f'Checksum mismatch: {path.name}')
                doc_id, pages = ingest(db, path, entry['url'])
                documents.append({'name': path.stem, 'id': doc_id, 'pages': pages})
            search = Search.__new__(Search)
            search.db = db
            search.col = EmptyDenseIndex()
            results = []
            for case in cases:
                evidence = case.get('evidence') or []
                if not evidence:
                    continue
                names = {item['name']: item['id'] for item in documents}
                for e in evidence:
                    doc_id = names.get(e['document'])
                    if doc_id is None:
                        continue
                    hits = search.search(case['question'], document_id=doc_id, hybrid=True,
                                         parent=True, rerank=False)
                    results.append({'case': case['id'], 'document': e['document'],
                                    'gold_page': e['page'], 'pages': [h['page'] for h in hits],
                                    'found': any(h['page'] == e['page'] for h in hits)})
            output = {'scope': 'Isolated ingestion and document-scoped BM25 only, no dense index or generation',
                      'documents': documents, 'retrieval': results}
            with args.output.open('x', encoding='utf-8') as f:
                json.dump(output, f, indent=2)
            print(f'PDFs {len(documents)}, gold page hits {sum(r["found"] for r in results)}/{len(results)}')
        finally:
            db.close()


if __name__ == '__main__':
    main()
