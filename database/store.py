import json,sqlite3,pathlib,csv
ROOT=pathlib.Path(__file__).resolve().parents[1]
DB=ROOT/'data/processed/tenderai.sqlite'
def connect(path=DB):
 c=sqlite3.connect(path,timeout=30,check_same_thread=False);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c
def initialize(path=DB):
 path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 c=connect(path)
 try:
  c.executescript((ROOT/'database/schema.sql').read_text());c.executescript('''
 CREATE TABLE IF NOT EXISTS review_candidates(id TEXT PRIMARY KEY,document TEXT,page INTEGER,original_text TEXT,status TEXT DEFAULT 'unreviewed',reviewer TEXT,notes TEXT,structured_json TEXT,updated_at TEXT);
 CREATE TABLE IF NOT EXISTS review_events(id INTEGER PRIMARY KEY,candidate_id TEXT NOT NULL,reviewer TEXT NOT NULL,status TEXT NOT NULL,structured_json TEXT,notes TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP,FOREIGN KEY(candidate_id) REFERENCES review_candidates(id));
 CREATE TABLE IF NOT EXISTS pages(document_id TEXT NOT NULL,page INTEGER NOT NULL,text TEXT NOT NULL, PRIMARY KEY(document_id,page),FOREIGN KEY(document_id) REFERENCES documents(id));
 CREATE TABLE IF NOT EXISTS chunks(id TEXT PRIMARY KEY,document_id TEXT NOT NULL,page INTEGER NOT NULL,strategy TEXT NOT NULL,parent_id TEXT NOT NULL,text TEXT NOT NULL,FOREIGN KEY(document_id) REFERENCES documents(id));
 ''')
  if 'metadata_json' not in {row['name'] for row in c.execute('PRAGMA table_info(requirements)')}:
   c.execute('ALTER TABLE requirements ADD COLUMN metadata_json TEXT')
  c.commit();return c
 except Exception:
  c.rollback();c.close();raise
def seed(c):
 try:
  from database.demo_notices import seed_demo_notices
  notices=json.loads((ROOT/'data/processed/notices.json').read_text())
  for n in notices:
   pid=n.get('procedure-identifier')
   if pid:c.execute('INSERT OR IGNORE INTO procedures(id) VALUES (?)',(pid,))
   c.execute('INSERT OR IGNORE INTO notices(id,procedure_id,published,form_type,source_url,raw_json) VALUES(?,?,?,?,?,?)',(n['publication-number'],pid,n.get('publication-date'),n.get('form-type'),n.get('links',{}).get('html',{}).get('ENG'),json.dumps(n,ensure_ascii=False)))
  with (ROOT/'data/annotations/review_queue.csv').open(encoding='utf8',newline='') as f:
   for x in csv.DictReader(f):c.execute('INSERT OR IGNORE INTO review_candidates(id,document,page,original_text) VALUES(?,?,?,?)',(x['id'],x['document'],x['page'],x['original_text']))
  seed_demo_notices(c)
  c.commit()
 except Exception:
  c.rollback();raise
def record_review(c,id,reviewer,status,structured,notes):
 if not reviewer.strip():raise ValueError('Reviewer required')
 if status not in ('approved','rejected','uncertain'):raise ValueError('invalid status')
 data=json.loads(structured) if structured else {}
 if status=='approved' and not all(data.get(k) for k in ('procedure_id','target','mandatory_status')):raise ValueError('Approval requires procedure_id, target and mandatory_status')
 c.execute('INSERT INTO review_events(candidate_id,reviewer,status,structured_json,notes) VALUES(?,?,?,?,?)',(id,reviewer,status,structured,notes))
 c.execute('UPDATE review_candidates SET status=?,reviewer=?,notes=?,structured_json=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(status,reviewer,notes,structured,id));c.commit()
if __name__=='__main__':
 c=initialize();seed(c);print('notices',c.execute('select count(*) from notices').fetchone()[0],'candidates',c.execute('select count(*) from review_candidates').fetchone()[0])

def import_reviews(c, rows):
 """Import reviewed records from a trusted teammate without replacing local decisions.

 IDs and source text must match. Conflicts are reported, never silently overwritten.
 The caller must explain that an export is not identity-verified.
 """
 counts={'imported':0,'skipped':0,'conflicts':0};seen=set()
 with c:
  for item in rows:
   ident=item.get('id');status=item.get('status')
   if not ident or ident in seen:raise ValueError('Missing or duplicated candidate ID in file')
   seen.add(ident)
   if status not in ('approved','rejected','uncertain'):counts['skipped']+=1;continue
   local=c.execute('SELECT * FROM review_candidates WHERE id=?',(ident,)).fetchone()
   if not local or any(str(local[k])!=str(item.get(k,'')) for k in ('document','page','original_text')):
    counts['conflicts']+=1;continue
   reviewer=(item.get('reviewer') or '').strip();raw=item.get('structured_json') or '{}';notes=item.get('notes') or ''
   if not reviewer:raise ValueError(f'{ident}: reviewer is required')
   try:structured=json.loads(raw)
   except (TypeError,ValueError) as e:raise ValueError(f'{ident}: invalid JSON') from e
   if status=='approved' and not all(structured.get(k) for k in ('procedure_id','target','mandatory_status')):raise ValueError(f'{ident}: incomplete approved data')
   if local['status']!='unreviewed':
    if (local['status'],local['reviewer'],local['structured_json'] or '{}',local['notes'] or '')==(status,reviewer,raw,notes):counts['skipped']+=1
    else:counts['conflicts']+=1
    continue
   c.execute('INSERT INTO review_events(candidate_id,reviewer,status,structured_json,notes) VALUES(?,?,?,?,?)',(ident,reviewer,status,raw,notes))
   c.execute('UPDATE review_candidates SET status=?,reviewer=?,notes=?,structured_json=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(status,reviewer,notes,raw,ident));counts['imported']+=1
 return counts
