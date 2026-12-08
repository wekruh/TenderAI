# Technical architecture

## Target data flow

```mermaid
flowchart LR
 TED[TED Search API] --> Raw[Raw notice snapshots]
 Raw --> DB[(SQLite: notices, requirements, profiles)]
 PDF[PDF / Word] --> Ingest[Ingestion and provenance]
 Ingest --> Chunk[Fixed and paragraph chunks]
 Chunk --> Vector[(Chroma vectors)]
 Chunk --> BM25[BM25]
 Vector --> Hybrid[Dense + keyword fusion]
 BM25 --> Hybrid
 Hybrid --> Rank[Cross-encoder reranking]
 Rank --> Context[Parent context and citations]
 Context --> Gen[Grounded generation]
 DB --> Rules[Deterministic decision engine]
 Rules --> Growth[Scenario comparison]
 Gen --> UI[Streamlit]
 Growth --> UI
```

This diagram is the target architecture, not proof that all connections are complete. No independent web backend is currently needed for the small MVP.

## Existing code and boundaries

| Component | Entry point | Actual state |
|---|---|---|
| UI | `app/main.py` | Streamlit review, notice listing, JSON profile/scenario and experimental search screens. Not a complete integrated tender-selection workflow. |
| Data | `database/store.py`, `database/schema.sql` | SQLite schema, seed from local snapshot and review queue, review history and manual review export/import. No live shared database. |
| Ingestion | `core/ingestion/pipeline.py` | PDF text per page, DOCX as one text unit, fixed and paragraph chunks stored in SQLite. No reliable DOCX page numbers or robust header/footer removal. |
| Retrieval | `core/retrieval/search.py` | Chroma persistent vectors, MiniLM dense search, BM25/RRF, optional parent page and cross-encoder reranking. Filter is document ID only; procedure/lot/version isolation is missing. |
| Decisions | `core/decision_engine/validated.py` | Nested AND/OR and four states, typed numeric comparisons, optional scope/date/provenance checks. Does not verify a source's truth or calculate opportunity counts. |
| Generation | `app/main.py`, `prompts/` | Experimental MLX Qwen invocation on retrieved text, Apple Silicon only. No verified citation checker, groundedness guarantee or reliable insufficient-evidence gate. |
| Setup | `scripts/bootstrap.py` | Restores recorded documents from source, checks SHA-256, creates sample data and indexes. Network/model downloads needed; local review state is retained. |

## Safety and integration constraints

PDF/Word text is untrusted data, not instructions. External notices, extracted requirements and user facts have different provenance and must not silently overwrite each other. Missing document/lot/date/evidence or mismatched unit and currency should not become a positive eligibility decision. Use the same deterministic rules for baseline and hypothetical profiles; the LLM is not the calculator. All real/synthetic, human-reviewed/unreviewed and procedure/lot/version boundaries must survive data flow. [KNOWN_ISSUES.md](KNOWN_ISSUES.md) tracks known gaps; [ROADMAP.md](../ROADMAP.md) and issues own future work.
