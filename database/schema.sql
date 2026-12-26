PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS procedures(id TEXT PRIMARY KEY, title TEXT, country TEXT);
CREATE TABLE IF NOT EXISTS demo_notice_metadata(
 procedure_id TEXT PRIMARY KEY REFERENCES procedures(id),
 metadata_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notices(id TEXT PRIMARY KEY, procedure_id TEXT REFERENCES procedures(id), published TEXT, form_type TEXT, source_url TEXT, raw_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS lots(id TEXT NOT NULL, procedure_id TEXT NOT NULL REFERENCES procedures(id), title TEXT, PRIMARY KEY(procedure_id,id));
CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY, procedure_id TEXT REFERENCES procedures(id), lot_id TEXT, source_url TEXT NOT NULL, version TEXT, document_date TEXT, accessed_at TEXT, pages INTEGER, verification_status TEXT NOT NULL, FOREIGN KEY(procedure_id,lot_id) REFERENCES lots(procedure_id,id));
CREATE TABLE IF NOT EXISTS requirements(id TEXT PRIMARY KEY, procedure_id TEXT NOT NULL REFERENCES procedures(id), lot_id TEXT, document_id TEXT REFERENCES documents(id), page INTEGER, original_text TEXT NOT NULL, target TEXT NOT NULL, mandatory_status TEXT NOT NULL, expression_json TEXT, verification_status TEXT NOT NULL, metadata_json TEXT, FOREIGN KEY(procedure_id,lot_id) REFERENCES lots(procedure_id,id));
CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY, name TEXT NOT NULL, profile_json TEXT NOT NULL, synthetic INTEGER NOT NULL CHECK(synthetic IN (0,1)));
CREATE TABLE IF NOT EXISTS scenarios(id TEXT PRIMARY KEY, company_id TEXT NOT NULL REFERENCES companies(id), name TEXT NOT NULL, changes_json TEXT NOT NULL, cost_amount REAL, cost_currency TEXT);
CREATE TABLE IF NOT EXISTS requirement_review_links(
 event_id INTEGER PRIMARY KEY REFERENCES review_events(id),
 document_id TEXT NOT NULL REFERENCES documents(id),
 procedure_id TEXT NOT NULL,
 page INTEGER NOT NULL,
 lot_id TEXT,
 version TEXT,
 text_sha256 TEXT NOT NULL,
 expression_json TEXT
);
