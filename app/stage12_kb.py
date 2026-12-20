"""Local document knowledge index. Extracted records remain unreviewed candidates."""
import hashlib
import json
import re
import sqlite3

from app.stage9_tables import parse_table_page, _field

_STOP = set("what which when where who how many much is are the a an of for to in on and or must does do be required contract tender please".split())
_TOKEN = re.compile(r"[a-z]+|\d+", re.I)
_HEADING = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?\s+\S|[A-Z][A-Z\s/&-]{4,90}$)")
_PATTERNS = {
    "money": r"(?:£|€|\$)\s*\d[\d,.]*|\b\d[\d,.]*\s*(?:GBP|EUR|USD)\b",
    "date": r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
    "duration": r"\b\d+\s+(?:days?|weeks?|months?|years?|hours?)\b",
    "eligibility": r"\b(?:must|shall|required|eligible|eligibility|minimum|unless|exception)\b",
}


def tokens(text):
    return {w.lower() for w in _TOKEN.findall(text or "") if w.lower() not in _STOP}


def facts(text):
    return [{"type": kind, "text": m.group(), "start": m.start(), "end": m.end()}
            for kind, pattern in _PATTERNS.items()
            for m in re.finditer(pattern, text, re.I)]


class DocumentKB:
    """SQLite candidates indexed by document and physical page. No reviewed facts."""
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
          id TEXT PRIMARY KEY, sha256 TEXT, procedure_id TEXT, lot_id TEXT, version TEXT);
        CREATE TABLE IF NOT EXISTS records (
          id TEXT PRIMARY KEY, document_id TEXT NOT NULL, page INTEGER NOT NULL,
          kind TEXT NOT NULL, heading TEXT, text TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS records_doc ON records(document_id, page);
        """)

    def close(self):
        self.db.close()

    def ingest(self, document_id, pages, procedure_id=None, lot_id=None, version=None, sha256=None):
        pages = list(pages)
        digest = sha256 or hashlib.sha256("\f".join(pages).encode()).hexdigest()
        records = []
        heading = ""
        for page, content in enumerate(pages, 1):
            blocks = re.split(r"\n\s*\n", content or "")
            for block in blocks:
                block = block.strip()
                if not block:
                    continue
                lines = block.splitlines()
                if len(lines[0]) < 110 and _HEADING.match(lines[0].strip()):
                    heading = lines[0].strip()
                records.append((page, "clause", heading, block,
                                {"facts": facts(block), "review_status": "unreviewed",
                                 "uncertainty": ["heuristic_clause_boundary"]}))
            for row in parse_table_page(content, page):
                headers, cells = row["headers"], row["cells"]
                fields = {}
                for key in ("description", "quantity", "frequency", "price", "unit"):
                    indices = [i for i, h in enumerate(headers) if _field(h) == key]
                    fields[key] = cells[indices[0]] if len(indices) == 1 else None
                if fields["description"] is None and headers and _field(headers[0]) is None:
                    fields["description"] = cells[0]
                records.append((page, "table", row.get("heading") or heading, row["text"],
                                {**fields, "headers": headers, "cells": cells, "facts": facts(row["text"]),
                                 "review_status": "unreviewed",
                                 "uncertainty": ["approximate_column_alignment"]}))
        with self.db:
            self.db.execute("DELETE FROM records WHERE document_id=?", (document_id,))
            self.db.execute("INSERT OR REPLACE INTO documents VALUES (?,?,?,?,?)",
                            (document_id, digest, procedure_id, lot_id, version))
            for i, (page, kind, title, text, payload) in enumerate(records):
                rid = hashlib.sha256(f"{document_id}:{digest}:{page}:{i}".encode()).hexdigest()
                for direction, neighbor in (("previous", i - 1), ("next", i + 1)):
                    if 0 <= neighbor < len(records) and records[neighbor][0] == page and records[neighbor][1] == kind:
                        payload[direction + "_text"] = records[neighbor][3]
                payload["document_sha256"] = digest
                self.db.execute("INSERT INTO records VALUES (?,?,?,?,?,?,?)",
                                (rid, document_id, page, kind, title, text, json.dumps(payload)))
        return len(records)

    def _records(self, document_id, **scope):
        sql = """SELECT r.*, d.sha256, d.procedure_id, d.lot_id, d.version
                 FROM records r JOIN documents d ON r.document_id=d.id WHERE r.document_id=?"""
        args = [document_id]
        for key in ("procedure_id", "lot_id", "version"):
            if scope.get(key) is not None:
                sql += f" AND d.{key}=?"
                args.append(scope[key])
        for row in self.db.execute(sql + " ORDER BY r.page, r.rowid", args):
            item = dict(row)
            item.update(json.loads(item.pop("payload")))
            item["document_id"] = document_id
            item["sha256"] = row["sha256"]
            yield item

    def table_rows(self, document_id, **scope):
        return [r for r in self._records(document_id, **scope) if r["kind"] == "table"]

    def retrieve(self, question, document_id, limit=5, **scope):
        query = tokens(question)
        ranked = []
        for record in self._records(document_id, **scope):
            overlap = query & tokens(record["text"])
            if not overlap:
                continue
            score = len(overlap) + 0.5 * len(query & tokens(record["heading"]))
            requested = facts(question)
            if re.search(r"\b(?:deadline|date|when)\b", question, re.I):
                score += 0.5 * any(f["type"] == "date" for f in record["facts"])
            if re.search(r"\b(?:minimum|eligible|eligibility|must|required)\b", question, re.I):
                score += 0.5 * any(f["type"] == "eligibility" for f in record["facts"])
            if re.search(r"\b(?:cost|amount|turnover|price|value|fee)\b", question, re.I):
                score += 0.5 * any(f["type"] == "money" for f in record["facts"])
            ranked.append((score, record))
        ranked.sort(key=lambda pair: -pair[0])
        return [dict(record, score=score) for score, record in ranked[:limit]]
