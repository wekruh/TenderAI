# Local browser flow check

The Playwright smoke test opens actual headless Chrome against a loopback-only
Streamlit server. It uses a new SQLite database, upload directory and Chroma
index. It uploads two pinned public PDFs, indexes them with local CPU MiniLM
embeddings, generates a cited English answer with CUDA NF4, and runs the
experimental F extractor. It saves a synthetic company and scenario, imports
existing machine-extracted draft fixtures, and opens the Growth comparison.
No human approval is created. Reranking is disabled in this smoke.

Set the following environment variables before running
`python scripts/browser_flow_smoke.py`.

- `TENDERAI_TEST_DIR` must be an existing empty directory outside the repository.
- `TENDERAI_CHROME` points to the installed Chrome executable.
- `TENDERAI_EMBED_PATH` points to the local MiniLM snapshot.
- `TENDERAI_BASE_MODEL` and `TENDERAI_ADAPTER` point to the local Qwen 3B
  snapshot and V5 adapter.

Playwright, Streamlit, Chroma, sentence-transformers and the model dependencies
must be installed. The test performs GPU inference and should run under the
resource monitor. Keep Hugging Face offline when using cached files. The test
leaves its isolated database, index and logs in the specified directory for
inspection.

The monitored Windows run completed with two uploads, a cited answer, valid F
output, and a Growth comparison using two machine-extracted draft records.
The browser check establishes the exercised path only. It does not establish
independent semantic accuracy or complete eligibility.
