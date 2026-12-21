# Live scoped QA integration

The existing Akış and Kaynaklı arama answer buttons run the live CPU
Stage 14/16/17 baseline, Stage 19 deterministic routing and incremental
selection, then the Stage 22 targeted verifier against the ingested pages
for retrieved documents. No cached predictions or reference answers are used.
The MiniLM intent model and C+ generator are not part of this CPU baseline.
The existing generator remains available as fallback. Exact source quotes,
physical pages, procedure, lot and version remain attached to the result.
Missing version metadata is displayed as unspecified. Results remain unreviewed.
Ambiguous documents and unresolved lot requests abstain. Other questions retain
the existing generator path when no scoped candidate is available.

Start from the configured project environment with `streamlit run app/main.py`.
Upload a PDF under Belge yükle with its procedure identifier, then search that
procedure in Kaynaklı arama. Enable answer generation and select Yanıt üret.
Existing retrieval setup and model dependencies are still needed for the
ordinary search and generator fallback respectively.

On the configured Windows machine, run this command from the repository root.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start_demo.ps1
```

The script uses existing local Python environments and model assets, copies
the designated rehearsal state on first launch, and starts Streamlit at
`http://127.0.0.1:8501`. Stop it with Ctrl+C. The demo uses CPU embeddings
and disables generator fallback. Unsupported questions show insufficient
evidence, and source search remains available. Use `-Port 8502` if needed.

The integration does not establish independent answer accuracy. The Stage 22
development results and known limitations remain in [the report](STAGE22-QA.md).
The application stores extracted PDF text, whose layout may differ from the
Stage 22 experimental index. Check the original PDF for tables and scope.

Seven live adapter tests, 20 Stage 19 tests and 31 Stage 22 tests passed. Task validation reported
38 tasks, 14 requirements and zero errors. A headless Streamlit browser smoke
uploaded a synthetic PDF and displayed the named-lot value and citation.
The smoke used an isolated database and a lightweight SQLite retrieval/index
substitute because the existing test environment lacked complete dependencies.
A second headless smoke used the actual offline launcher, local MiniLM
embedding retrieval and Chroma with an isolated database. Upload, indexing,
search, scoped answer and citation passed. The guarded run used CPU embeddings
and did not exercise generator inference. An earlier full-generator fallback
attempt hit the RAM guard and was stopped. No weights were downloaded or trained.
The offline launcher now checks commit and RAM headroom and samples every second.
The PowerShell launcher was tested with an isolated state and port. The
browser verified actual PDF upload, retrieval, cited answer and
insufficient-evidence handling for an unsupported question.
