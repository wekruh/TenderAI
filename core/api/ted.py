"""Live TED (Tenders Electronic Daily) search API client (REQ-API-001).

Same request format as scripts/collect_ted.py, which produced the checked-in snapshot.
POST https://api.ted.europa.eu/v3/notices/search with an expert query; no API key needed.
"""
import datetime as dt
import json
import ssl
import urllib.error
import urllib.request

ENDPOINT = 'https://api.ted.europa.eu/v3/notices/search'
FIELDS = ['publication-number', 'publication-date', 'notice-title', 'classification-cpv', 'notice-type', 'form-type',
          'buyer-name', 'procedure-identifier']
IT_CPV = {'72000000': 'IT services', '72200000': 'Software programming and consultancy', '72210000': 'Programming services of packaged software',
          '72400000': 'Internet services', '72500000': 'Computer-related services', '48000000': 'Software packages and information systems'}


class TedError(RuntimeError):
    pass


def build_query(cpv_codes, date_from, date_to):
    if not cpv_codes:
        raise ValueError('at least one CPV code is required')
    for code in cpv_codes:
        if not str(code).isdigit() or len(str(code)) != 8:
            raise ValueError(f'invalid CPV code: {code}')
    if date_from > date_to:
        raise ValueError('date_from must not be after date_to')
    return (f'classification-cpv IN ({", ".join(str(c) for c in cpv_codes)}) AND publication-date >= {date_from:%Y%m%d} '
            f'AND publication-date <= {date_to:%Y%m%d} SORT BY publication-date DESC')


def request_body(query, limit=25, page=1):
    if not 1 <= limit <= 250:
        raise ValueError('limit must be between 1 and 250')
    return {'query': query, 'fields': FIELDS, 'page': page, 'limit': limit, 'scope': 'ALL', 'paginationMode': 'PAGE_NUMBER'}


def search(cpv_codes, date_from, date_to, limit=25, page=1, timeout=40, opener=None):
    """Return (notices, total_count). Raises TedError with a readable message on failure."""
    body = request_body(build_query(cpv_codes, date_from, date_to), limit, page)
    req = urllib.request.Request(ENDPOINT, json.dumps(body).encode(), {'Content-Type': 'application/json', 'User-Agent': 'TenderAI-academic/1.0'})
    try:
        if opener is None:
            try:
                import certifi
                ctx = ssl.create_default_context(cafile=certifi.where())
            except ImportError:
                ctx = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as res:
                raw = res.read()
        else:
            raw = opener(req, timeout)
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode('utf-8', 'replace') if hasattr(e, 'read') else ''
        raise TedError(f'TED API HTTP {e.code}: {detail}') from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise TedError(f'TED API unreachable: {e}') from e
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise TedError('TED API returned invalid JSON') from e
    notices = data.get('notices')
    if not isinstance(notices, list):
        raise TedError(f'Unexpected TED response keys: {sorted(data)[:8]}')
    return notices, data.get('totalNoticeCount', len(notices))


def first_text(value):
    """TED multilingual fields: {'eng': 'x'} or {'eng': ['x']}; prefer English."""
    if isinstance(value, dict):
        v = value.get('eng') or next(iter(value.values()), None)
        return v[0] if isinstance(v, list) and v else v
    return value


def summarize(notice):
    number = notice.get('publication-number')
    link = ((notice.get('links') or {}).get('html') or {}).get('ENG') or f'https://ted.europa.eu/en/notice/-/detail/{number}'
    return {'publication_number': number, 'date': (notice.get('publication-date') or '')[:10], 'form_type': notice.get('form-type'),
            'title': first_text(notice.get('notice-title')), 'buyer': first_text(notice.get('buyer-name')),
            'cpv': ', '.join(sorted(set(notice.get('classification-cpv') or []))), 'procedure_id': notice.get('procedure-identifier'), 'link': link}


def store(conn, notices):
    """Upsert notices into the notices/procedures tables (same columns as database.store.seed). Returns (new, updated)."""
    new = updated = 0
    for n in notices:
        number = n.get('publication-number')
        if not number:
            continue
        pid = n.get('procedure-identifier')
        if pid:
            conn.execute('INSERT OR IGNORE INTO procedures(id) VALUES (?)', (pid,))
        exists = conn.execute('SELECT 1 FROM notices WHERE id=?', (number,)).fetchone()
        conn.execute('INSERT INTO notices(id,procedure_id,published,form_type,source_url,raw_json) VALUES(?,?,?,?,?,?) '
                     'ON CONFLICT(id) DO UPDATE SET procedure_id=excluded.procedure_id, published=excluded.published, '
                     'form_type=excluded.form_type, source_url=excluded.source_url, raw_json=excluded.raw_json',
                     (number, pid, n.get('publication-date'), n.get('form-type'), summarize(n)['link'], json.dumps(n, ensure_ascii=False)))
        updated += bool(exists)
        new += not exists
    conn.commit()
    return new, updated


def default_window(days=30, today=None):
    today = today or dt.date.today()
    return today - dt.timedelta(days=days), today
