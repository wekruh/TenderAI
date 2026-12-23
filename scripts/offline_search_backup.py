"""Read-only, local BM25 source search for an offline demo fallback."""
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import streamlit as st
from rank_bm25 import BM25Okapi


def search_pages(database, question, limit=5):
    """Return attributable source chunks without modifying the database."""
    uri = Path(database).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        rows = connection.execute(
            "SELECT c.document_id, c.page, c.text, d.procedure_id, d.source_url "
            "FROM chunks c JOIN documents d ON c.document_id=d.id "
            "WHERE c.strategy='fixed' ORDER BY c.document_id,c.page,c.id"
        ).fetchall()
    tokens = lambda text: re.findall(r"\w+", text.lower())
    query = tokens(question)
    if not rows or not query:
        return []
    scores = BM25Okapi([tokens(row[2]) for row in rows]).get_scores(query)
    matching = [i for i, row in enumerate(rows) if set(query) & set(tokens(row[2]))]
    order = sorted(matching, key=lambda i: -scores[i])
    return [(rows[i], float(scores[i])) for i in order][:limit]


def main():
    st.title("TenderAI · Offline source search")
    st.info("Backup mode shows source chunks. It does not generate answers or make eligibility decisions.")
    question = st.text_input("Search question in English")
    if st.button("Search sources") and question.strip():
        results = search_pages(Path(os.environ["TENDERAI_DEMO_STATE"]) /
                               "data/processed/tenderai.sqlite", question)
        if not results:
            st.warning("No matching sources found.")
        for (document, page, text, procedure, url), _ in results:
            st.subheader(f"{procedure or document[:12]} · Page {page}")
            st.text(text)
            st.caption(f"Document: {document} · Source: {url or 'Unknown'}")


if __name__ == "__main__":
    main()
