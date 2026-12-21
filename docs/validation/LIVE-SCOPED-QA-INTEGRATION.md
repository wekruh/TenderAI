# Live scoped QA integration

The existing Akış and Kaynaklı arama answer buttons first try the Stage 22
targeted verifier against the ingested pages for retrieved documents. No
cached predictions or reference answers are used. Exact source quotes,
physical pages, procedure, lot and version remain attached to the result.
Missing version metadata is displayed as unspecified. Results remain unreviewed.
Ambiguous documents and unresolved lot requests abstain. Other questions retain
the existing generator path when no scoped candidate is available.

Start from the configured project environment with `streamlit run app/main.py`.
Upload a PDF under Belge yükle with its procedure identifier, then search that
procedure in Kaynaklı arama. Enable answer generation and select Yanıt üret.
Existing retrieval setup and model dependencies are still needed for the
ordinary search and generator fallback respectively.

The integration does not establish independent answer accuracy. The Stage 22
development results and known limitations remain in [the report](STAGE22-QA.md).
The application stores extracted PDF text, whose layout may differ from the
Stage 22 experimental index. Check the original PDF for tables and scope.

Five live adapter tests and 31 Stage 22 tests passed. Task validation reported
38 tasks, 14 requirements and zero errors. A headless Streamlit browser smoke
uploaded a synthetic PDF and displayed the named-lot value and citation.
The smoke used an isolated database and a lightweight SQLite retrieval/index
substitute because the existing test environment lacked complete dependencies.
Production embedding retrieval and model generation were not exercised.
No model was loaded, trained or downloaded.
