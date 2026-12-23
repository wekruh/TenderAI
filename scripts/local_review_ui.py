"""Loopback-only review of unreviewed JSONL candidates. No training export."""
import argparse
import ctypes
import hashlib
import html
import json
import os
import secrets
import shutil
import sqlite3
import sys
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from finetune.schema import validate_target
from scripts.uk_review_simple import render_page, summary_page
DECISIONS = ('approved', 'rejected', 'edited', 'unsure')
MAX_BODY = 1024 * 1024


def file_hash(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def local_path(path):
    path = Path(path)
    if str(path).startswith(('\\\\', '//')):
        raise ValueError('Network paths are not supported')
    path = path.resolve()
    if os.name == 'nt' and ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) == 4:
        raise ValueError('Mapped network drives are not supported')
    return path


def resource_check(directory):
    if shutil.disk_usage(directory).free < 30 * 1024**3:
        raise RuntimeError('At least 30 GiB free disk space is required')
    if os.name == 'nt':
        class MemoryStatus(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong),
                        ('total_phys', ctypes.c_ulonglong), ('avail_phys', ctypes.c_ulonglong),
                        ('total_page', ctypes.c_ulonglong), ('avail_page', ctypes.c_ulonglong),
                        ('total_virtual', ctypes.c_ulonglong), ('avail_virtual', ctypes.c_ulonglong),
                        ('avail_extended', ctypes.c_ulonglong)]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise RuntimeError('Cannot check system memory')
        used = status.load / 100
    else:
        used = 1 - os.sysconf('SC_AVPHYS_PAGES') / os.sysconf('SC_PHYS_PAGES')
    if used >= .9:
        raise RuntimeError('System RAM usage must remain below 90%')


def load_candidates(manifest):
    from pypdf import PdfReader
    rows = {}
    checked = {}
    for line in local_path(manifest).read_text(encoding='utf-8').splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        ident = row.get('id')
        if not isinstance(ident, str) or not ident.strip() or ident in rows:
            raise ValueError('Candidate IDs must be nonempty and unique')
        if row.get('review_status') != 'unreviewed':
            raise ValueError('Only unreviewed source candidates are accepted')
        if not all(isinstance(row.get(k), str) and row[k].strip()
                   for k in ('document_path', 'document', 'excerpt', 'sha256', 'source_url')):
            raise ValueError(f'{ident}: missing source metadata')
        path = local_path(row['document_path'])
        if not path.is_file():
            raise ValueError(f'{ident}: PDF missing')
        if path not in checked:
            with path.open('rb') as f:
                if f.read(5) != b'%PDF-':
                    raise ValueError(f'{ident}: not a PDF')
            checked[path] = (file_hash(path), len(PdfReader(path).pages))
        if checked[path][0] != row['sha256']:
            raise ValueError(f'{ident}: PDF hash mismatch')
        if type(row.get('page')) is not int or not 1 <= row['page'] <= checked[path][1]:
            raise ValueError(f'{ident}: invalid page')
        if not isinstance(row.get('candidate'), dict):
            raise ValueError(f'{ident}: candidate must be an object')
        fingerprint = hashlib.sha256(json.dumps(row, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        rows[ident] = {**row, '_path': path, '_fingerprint': fingerprint}
    if not rows:
        raise ValueError('No candidates')
    return rows


class ReviewStore:
    def __init__(self, path):
        self.path = local_path(path)
        if self.path.is_relative_to(ROOT):
            raise ValueError('Store reviews outside the repository')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS drafts (
                    fingerprint TEXT PRIMARY KEY, reviewer TEXT NOT NULL,
                    candidate TEXT NOT NULL, notes TEXT NOT NULL, revision INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS decisions (
                    id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL, status TEXT NOT NULL,
                    reviewer TEXT NOT NULL, candidate TEXT NOT NULL, notes TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            ''')

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, fingerprint, candidate):
        with self.connect() as db:
            draft = db.execute('SELECT * FROM drafts WHERE fingerprint=?', (fingerprint,)).fetchone()
            decision = db.execute('SELECT * FROM decisions WHERE fingerprint=? ORDER BY id DESC LIMIT 1',
                                  (fingerprint,)).fetchone()
        return (dict(draft) if draft else {'reviewer': '', 'candidate': json.dumps(candidate, ensure_ascii=False, indent=2),
                                           'notes': '', 'revision': 0},
                dict(decision) if decision else None)

    def validate_candidate(self, candidate, status, fingerprint):
        try:
            errors = validate_target(json.loads(candidate))
        except (ValueError, TypeError) as exc:
            raise ValueError('Candidate must be valid JSON') from exc
        if errors:
            raise ValueError('Invalid candidate: ' + '; '.join(errors))

    def save(self, fingerprint, reviewer, candidate, notes, revision, status=None):
        if not all(isinstance(x, str) for x in (reviewer, candidate, notes)):
            raise ValueError('Reviewer, candidate and notes must be text')
        if status is not None:
            if status not in DECISIONS or not reviewer.strip():
                raise ValueError('A valid decision and reviewer name are required')
            if status in ('approved', 'edited'):
                self.validate_candidate(candidate, status, fingerprint)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            current = db.execute('SELECT revision FROM drafts WHERE fingerprint=?', (fingerprint,)).fetchone()
            if (current['revision'] if current else 0) != revision:
                raise ValueError('This draft changed in another tab. Reload before saving')
            db.execute('INSERT OR REPLACE INTO drafts VALUES (?,?,?,?,?)',
                       (fingerprint, reviewer, candidate, notes, revision + 1))
            if status:
                db.execute('INSERT INTO decisions(fingerprint,status,reviewer,candidate,notes) VALUES (?,?,?,?,?)',
                           (fingerprint, status, reviewer.strip(), candidate, notes))
        return revision + 1

    def remember(self, ident):
        with self.connect() as db:
            db.execute('INSERT OR REPLACE INTO state VALUES (?,?)', ('last', ident))

    def last(self):
        with self.connect() as db:
            row = db.execute("SELECT value FROM state WHERE key='last'").fetchone()
        return row['value'] if row else None

    def reviewed_fingerprints(self):
        with self.connect() as db:
            return {r['fingerprint'] for r in db.execute('SELECT DISTINCT fingerprint FROM decisions')}


def make_server(rows, store, port=0, check=resource_check, translations=None):
    token = secrets.token_urlsafe(32)
    uk_mode = bool(rows) and all(r.get('_kind') == 'uk' for r in rows.values())
    translations = translations or {}

    def uk_feedback():
        by_fingerprint = store.feedback()
        return {i: by_fingerprint[r['_fingerprint']] for i, r in rows.items()
                if r['_fingerprint'] in by_fingerprint}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def allowed(self):
            host = self.headers.get('Host', '')
            return host in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')

        def response(self, code, body, content_type='text/plain; charset=utf-8'):
            data = body.encode('utf-8') if isinstance(body, str) else body
            self.send_response(code)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'same-origin')
            self.send_header('Content-Security-Policy',
                             f"default-src 'self'; script-src 'nonce-{token}'; style-src 'unsafe-inline'; "
                             "frame-src 'self'; frame-ancestors 'self'; base-uri 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if not self.allowed():
                return self.response(403, 'Invalid host')
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            ident = query.get('id', [None])[0]
            if uk_mode and url.path == '/complete':
                return self.response(200, summary_page(rows, uk_feedback()), 'text/html; charset=utf-8')
            if url.path == '/pdf':
                if ident not in rows:
                    return self.response(404, 'Unknown candidate')
                row = rows[ident]
                if row.get('_kind') == 'uk':
                    return self.response(404, 'No PDF for this source')
                if file_hash(row['_path']) != row['sha256']:
                    return self.response(409, 'Source PDF changed')
                path = row['_path']
                self.send_response(200)
                self.send_header('Content-Type', 'application/pdf')
                self.send_header('Content-Length', str(path.stat().st_size))
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                with path.open('rb') as f:
                    shutil.copyfileobj(f, self.wfile)
                return
            if url.path != '/':
                return self.response(404, 'Not found')
            try:
                check(store.path.parent)
            except RuntimeError as exc:
                return self.response(503, str(exc))
            ident = ident or store.last() or next(iter(rows))
            if ident not in rows:
                return self.response(404, 'Unknown candidate')
            store.remember(ident)
            row = rows[ident]
            draft, decision = store.get(row['_fingerprint'], row['candidate'])
            if uk_mode:
                page = render_page(rows, ident, uk_feedback(), decision['status'] if decision else None,
                                   token, translations)
                return self.response(200, page, 'text/html; charset=utf-8')
            reviewed_set = store.reviewed_fingerprints()
            reviewed = sum(r['_fingerprint'] in reviewed_set for r in rows.values())
            escape = lambda value: html.escape(str(value if value is not None else ''), quote=True)
            nav = ''.join(f'<a href="/?{urlencode({"id": key})}">{escape(key)}</a> ' for key in rows)
            ids = list(rows)
            next_id = ids[(ids.index(ident) + 1) % len(ids)]
            pdf = '/pdf?' + urlencode({'id': ident}) + f'#page={row["page"]}'
            meta = ' · '.join(escape(row.get(k) or 'unknown') for k in ('document', 'procedure', 'lot', 'version'))
            source_panel = f'''<p>Page {row['page']} · Source: {escape(row['source_url'])}<br>
            SHA-256: {escape(row['sha256'])}</p><h3>English excerpt</h3><pre>{escape(row['excerpt'])}</pre><h3>Source PDF</h3>
            <a href="{escape(pdf)}" target="_blank" rel="noopener">Open source page</a>
            <iframe src="{escape(pdf)}"></iframe>'''
            candidate_editor = f'''<label>Candidate JSON<textarea name="candidate" rows="20">{escape(draft['candidate'])}</textarea></label>'''
            editor_script = ''
            previous = escape(decision['status'] if decision else 'unreviewed')
            buttons = ''.join(f'<button name="status" value="{s}">{s.title()}</button> ' for s in DECISIONS)
            body = f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>Local candidate review</title>
            <style>body{{font:16px system-ui;margin:1.5em}} main{{display:grid;grid-template-columns:1fr 1fr;gap:1em}}
            textarea,input{{width:100%;box-sizing:border-box}} iframe{{width:100%;height:70vh;border:1px solid #aaa}}
            a,button{{margin:.2em}} pre{{white-space:pre-wrap}} nav{{max-height:8em;overflow:auto}}
            #uk-editor label{{display:block;margin:.4em 0}} #uk-editor fieldset{{margin:.7em 0;padding:.7em}}
            #uk-editor select{{max-width:100%}}</style>
            <h1>Local candidate review</h1><p>Reviewed {reviewed}/{len(rows)} · Current decision: {previous}</p>
            <p>Review the source yourself. Decisions are local and do not authorize training.
            Reuse rights: {escape(row.get('rights') or 'unknown')}.</p>
            <a class="navigate" href="/?{urlencode({'id': next_id})}">Next candidate</a>
            <nav>{nav}</nav><h2>{escape(ident)}</h2><p>{meta}</p>
            <p>Draft note: {escape(row.get('draft_note') or 'none')}</p>
            <main><section>{source_panel}</section>
            <section><h3>Structured candidate</h3><p>Check the source and edit the JSON if needed.
            Edited decisions remain separate from approvals.</p>
            <form method="post" action="/decision" id="review">
            <input type="hidden" name="token" value="{token}">
            <input type="hidden" name="id" value="{escape(ident)}">
            <input type="hidden" name="revision" value="{draft['revision']}" id="revision">
            <label>Reviewer name<input name="reviewer" value="{escape(draft['reviewer'])}" required></label>
            {candidate_editor}
            <label>Notes<textarea name="notes" rows="4">{escape(draft['notes'])}</textarea></label>
            <p id="save-status">Draft autosaves locally when JavaScript is enabled.</p>
            {buttons}</form></section></main>
            <script nonce="{token}">
            const form=document.getElementById('review'), statusLine=document.getElementById('save-status');
            let timer, chain=Promise.resolve(), failed=false;
            function queueSave() {{
              const data=Object.fromEntries(new FormData(form));
              chain=chain.then(async()=>{{
                data.revision=form.elements.revision.value;
                const res=await fetch('/draft',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify(data)}});
                if(!res.ok) throw Error(await res.text());
                form.elements.revision.value=(await res.json()).revision;
                statusLine.textContent='Draft saved locally'; failed=false;
              }}).catch(err=>{{statusLine.textContent=err.message;failed=true;}});
            }}
            form.addEventListener('input',()=>{{clearTimeout(timer);timer=setTimeout(queueSave,500);}});
            document.querySelectorAll('nav a, a.navigate').forEach(link=>link.addEventListener('click',async e=>{{
              e.preventDefault();clearTimeout(timer);queueSave();await chain;
              if(!failed) location.href=link.href;
            }}));
            form.addEventListener('submit',async e=>{{
              e.preventDefault();clearTimeout(timer);queueSave();await chain;
              if(failed) return;
              const data=new URLSearchParams(new FormData(form));data.set('status',e.submitter.value);
              try {{
                const res=await fetch('/decision',{{method:'POST',body:data}});
                if(!res.ok) throw Error(await res.text());
                location.href=res.url;
              }} catch(err) {{statusLine.textContent=err.message;}}
            }});
            </script>{editor_script}</html>'''
            self.response(200, body, 'text/html; charset=utf-8')

        def do_POST(self):
            allowed_paths = ('/feedback',) if uk_mode else ('/draft', '/decision')
            if not self.allowed() or self.path not in allowed_paths:
                return self.response(403, 'Forbidden')
            origin = self.headers.get('Origin')
            if origin and origin != 'http://' + self.headers.get('Host', ''):
                return self.response(403, 'Invalid origin')
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > MAX_BODY:
                    return self.response(413, 'Invalid request size')
                raw = self.rfile.read(length).decode('utf-8')
                data = json.loads(raw) if self.path == '/draft' else {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}
                if not isinstance(data, dict):
                    raise ValueError('Invalid request')
                if not secrets.compare_digest(data.get('token', ''), token):
                    return self.response(403, 'Invalid token')
                ident = data['id']
                if ident not in rows:
                    return self.response(404, 'Unknown candidate')
                if self.path == '/feedback':
                    check(store.path.parent)
                    store.save_feedback(rows[ident]['_fingerprint'], data.get('answer'), data.get('note', ''),
                                        int(data['revision']))
                    done = uk_feedback()
                    ids = list(rows)
                    pos = ids.index(ident)
                    following = ids[pos+1:] + ids[:pos+1]
                    next_id = next((i for i in following if i not in done), None)
                    location = '/?' + urlencode({'id': next_id}) if next_id else '/complete'
                    self.send_response(303)
                    self.send_header('Location', location)
                    self.send_header('Cache-Control', 'no-store')
                    self.end_headers()
                    return
                if self.path == '/decision' and data.get('status') not in DECISIONS:
                    raise ValueError('Invalid decision')
                check(store.path.parent)
                revision = store.save(rows[ident]['_fingerprint'], data.get('reviewer', ''),
                                     data.get('candidate', ''), data.get('notes', ''),
                                     int(data['revision']), data.get('status') if self.path == '/decision' else None)
                if self.path == '/draft':
                    return self.response(200, json.dumps({'revision': revision}), 'application/json')
                self.send_response(303)
                self.send_header('Location', '/?' + urlencode({'id': ident}))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
            except (ValueError, KeyError, TypeError, RuntimeError) as exc:
                self.response(409, str(exc))

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--db', type=Path, default=Path(os.environ.get('LOCALAPPDATA', Path.home())) /
                        'TenderAI-v6-review' / 'reviews.sqlite')
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    db_path = local_path(args.db)
    existing = db_path.parent
    while not existing.exists():
        existing = existing.parent
    resource_check(existing)
    rows = load_candidates(args.manifest)
    store = ReviewStore(db_path)
    with make_server(rows, store, args.port) as server:
        print(f'Local review: http://127.0.0.1:{server.server_port} (Ctrl+C to stop)', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
