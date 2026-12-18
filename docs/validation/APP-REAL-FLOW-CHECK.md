# Application flow checks

The application was checked using isolated local data. No default model or user
database was changed.

## Results and scope

- `python scripts/check_real_ingestion_flow.py --output <new-local-file>` ingested
  all nine pinned PDFs into a temporary SQLite database and checked document-scoped
  BM25 retrieval against the evaluation page references. 15 of 22 evidence pages
  were in the retrieved results. The diagnostic disables dense retrieval and
  reranking. It does not establish full hybrid retrieval accuracy.
- `scripts/check_v5_pdf_qa.py` ran the application answer guard with the pinned
  Qwen 3B base model in NF4 on five known PDFs. D05, D06, D08 and D11 retrieved
  and cited a gold page. D02 missed its gold page and abstained. This checks
  source citation behavior within known documents, not semantic accuracy of
  full corpus retrieval or V5 answer generation.
- `scripts/check_v5_growth_sources.py` checked five archived excerpts and
  hypothetical facts. Three passed strict source matching. EUSPA and EACEA
  were skipped because the source text did not match the strict check.
  Missing baseline facts remained unknown.
- `python -m unittest discover -s tests -p 'test_*flow*.py'` passed 9 tests
  with Streamlit installed. The Windows flow test now reuses its SQLite
  connection so it closes before temporary-directory cleanup.
- The same command with `test_growth.py` and `test_decision_safety.py`
  passed 10 tests each.

## Limits and decisions

The isolated environment included Streamlit, Chroma and sentence-transformers.
The pretrained embedding and reranking weights were not cached, so the full
semantic hybrid UI flow was not verified. The V5 F method remains an
experimental inference pipeline in the evaluation runner. No application
default was changed. An end-to-end UI test with the actual embedding,
reranking and adapter weights remains necessary before claiming integration.
The retrieved and generated outputs are local diagnostic evidence.
