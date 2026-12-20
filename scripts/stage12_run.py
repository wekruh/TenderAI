"""Monitored document-first evaluation. Inputs and outputs stay outside the repository."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import time
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def startup_ready(available_bytes):
    return available_bytes >= 5 * 1024**3


def prepare(work, base):
    if os.environ.get('TENDERAI_STAGE12_MONITORED') != '1':
        raise RuntimeError('Monitored launch required')
    from scripts.stage10_run import validate
    local = Path(os.environ['LOCALAPPDATA'])
    sys.path.append(str(local / 'TenderAI-app-check311/Lib/site-packages'))
    import chromadb
    from chromadb.config import Settings
    from sentence_transformers import SentenceTransformer
    from database.store import initialize
    from core.ingestion.pipeline import ingest
    from core.retrieval.search import Search
    from core.models.local_model import NF4LocalModel
    from app.grounded_qa import combined_base, generate_combined_answer
    from app.stage12_kb import DocumentKB
    from app.stage12_answer import answer_question
    from finetune.qa_v10_evaluation import source_names
    from pypdf import PdfReader

    rows = json.loads((work / 'questions.json').read_text(encoding='utf-8-sig'))
    validate(rows, work)
    index = work / 'index'
    if index.exists() or (work / 'results.jsonl').exists():
        raise FileExistsError('Use a fresh run directory')
    index.mkdir()
    db = initialize(index / 'tenderai.sqlite')
    kb = DocumentKB(index / 'knowledge.sqlite')
    search = Search.__new__(Search)
    search.db = db
    embed = local / 'TenderAI-retrieval-models/models--sentence-transformers--all-MiniLM-L6-v2/snapshots/1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
    search.embed = SentenceTransformer(str(embed), device='cpu')
    search.client = chromadb.PersistentClient(path=str(index / 'chroma'), settings=Settings(anonymized_telemetry=False))
    search.col = search.client.get_or_create_collection('tender_chunks', metadata={'hnsw:space': 'cosine'}, embedding_function=None)
    try:
        names = {}
        scopes = {}
        for procedure, name in sorted({(r['procedure'], r['document']) for r in rows}):
            digest = hashlib.sha256((work / name).read_bytes()).hexdigest()
            names[digest] = name
            scopes[procedure, name] = digest
            db.execute('INSERT OR IGNORE INTO procedures(id) VALUES (?)', (procedure,))
            ingest(db, work / name, 'local:' + name, procedure_id=procedure, version='source')
            pages = [p.extract_text() or '' for p in PdfReader(work / name).pages]
            kb.ingest(digest, pages, procedure_id=procedure, version='source', sha256=digest)
        search.index('fixed')
        with (work / 'prepared.jsonl').open('x', encoding='utf8', buffering=1) as out:
            for row in rows:
                start = time.monotonic()
                digest = scopes[row['procedure'], row['document']]
                hits = search.search(row['question'], k=5, strategy='fixed', hybrid=True, parent=True, focus=True, rerank=False, procedure_ids=[row['procedure']])
                evidence = kb.retrieve(row['question'], document_id=digest, limit=5, procedure_id=row['procedure'], version='source')
                out.write(json.dumps({'row': row, 'hits': hits, 'evidence': evidence, 'names': names}, ensure_ascii=False, default=str) + '\n')
                print(row['id'], flush=True)
    finally:
        kb.close()
        db.close()
        search.client._system.stop()


def infer(work, base):
    if os.environ.get('TENDERAI_STAGE12_MONITORED') != '1':
        raise RuntimeError('Monitored launch required')
    from core.models.local_model import NF4LocalModel
    from app.grounded_qa import combined_base, generate_combined_answer
    from app.stage12_answer import answer_question
    from finetune.qa_v10_evaluation import source_names
    model = NF4LocalModel(combined_base(base), adapter=None, device='cuda').load()
    with (work / 'prepared.jsonl').open(encoding='utf8') as inp, (work / 'results.jsonl').open('x', encoding='utf8', buffering=1) as out:
        for line in inp:
            item = json.loads(line)
            row = item['row']
            start = time.monotonic()
            with source_names(item['names']):
                baseline = generate_combined_answer(model, row['question'], item['hits'])
            hybrid = answer_question(row['question'], item['evidence'], baseline, model)
            out.write(json.dumps({'id': row['id'], 'question': row['question'], 'baseline': baseline, 'hybrid': hybrid, 'evidence': item['evidence'], 'seconds': round(time.monotonic()-start, 3)}, ensure_ascii=False, default=str) + '\n')
            print(row['id'], flush=True)


def worker(work, base):
    if os.environ.get('TENDERAI_STAGE12_MONITORED') != '1':
        raise RuntimeError('Monitored launch required')
    for mode in ('prepare', 'infer'):
        if mode == 'prepare' and os.environ.get('TENDERAI_STAGE12_INFER_ONLY') == '1':
            if not (work / 'prepared.jsonl').is_file():
                raise FileNotFoundError('Prepared records missing')
            continue
        if mode == 'infer' and os.environ.get('TENDERAI_STAGE12_PREPARE_ONLY') == '1':
            return
        if mode == 'infer':
            import psutil
            deadline = time.monotonic() + 600
            while not startup_ready(psutil.virtual_memory().available):
                if time.monotonic() >= deadline:
                    raise RuntimeError('Insufficient RAM headroom for model load')
                time.sleep(5)
        subprocess.run([sys.executable, str(Path(__file__).resolve()), mode, '--work', str(work), '--base', str(base)], check=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=['launch', 'launch-prepare', 'launch-infer', 'worker', 'prepare', 'infer', 'preflight'])
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--base', type=Path, required=True)
    a = p.parse_args()
    os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', HF_DATASETS_OFFLINE='1', ANONYMIZED_TELEMETRY='False', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', TOKENIZERS_PARALLELISM='false')
    if a.mode == 'worker':
        return worker(a.work, a.base)
    if a.mode == 'prepare':
        return prepare(a.work, a.base)
    if a.mode == 'infer':
        return infer(a.work, a.base)
    from scripts import monitor_gpu_job as monitor
    monitor.DEADLINE = datetime.now(timezone.utc) + timedelta(minutes=60)
    from scripts.stage10_run import resource_sample, resource_stop
    original_telemetry, original_stop = monitor.telemetry, monitor.stop_reason
    monitor.time = SimpleNamespace(sleep=lambda seconds: time.sleep(1))
    monitor.telemetry = lambda disk: resource_sample(original_telemetry, disk)
    monitor.stop_reason = lambda s, now: ('physical RAM reserve' if s['available_bytes'] <= 3 * 1024**3 else None) or resource_stop(s) or original_stop(s, now)
    sample = monitor.telemetry(a.work)
    reason = monitor.stop_reason(sample, datetime.now(timezone.utc))
    print(json.dumps({'sample': sample, 'stop': reason}), flush=True)
    if reason:
        raise RuntimeError(reason)
    if a.mode == 'preflight':
        return
    if a.mode == 'launch-infer' and not startup_ready(sample['available_bytes']):
        raise RuntimeError('At least 5 GiB available RAM required')
    os.environ['TENDERAI_STAGE12_MONITORED'] = '1'
    if a.mode == 'launch-prepare':
        os.environ['TENDERAI_STAGE12_PREPARE_ONLY'] = '1'
    if a.mode == 'launch-infer':
        os.environ['TENDERAI_STAGE12_INFER_ONLY'] = '1'
    sys.argv = ['monitor', '--duration-minutes', '60', '--log', str(a.work / 'monitor.jsonl'), '--disk', str(a.work), '--', sys.executable, str(Path(__file__).resolve()), 'worker', '--work', str(a.work), '--base', str(a.base)]
    return monitor.main()


if __name__ == '__main__':
    raise SystemExit(main())
