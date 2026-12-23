# Final browser rehearsal

The local Chrome/Streamlit smoke test ran against a fresh isolated SQLite
database and upload directory using `scripts/browser_flow_smoke.py`.
The test uploaded EUSPA and BUDG public PDFs, indexed them, displayed
citations for an English question, produced schema-valid V5/F extraction,
saved a synthetic company and hypothetical scenario, and displayed
TenderGrowth findings. No Streamlit exception was displayed.

The browser test checks that citations are shown. It does not establish
semantic correctness of the generated answer or complete legal eligibility.
The Growth step imported two machine-extracted draft rows for the loaded
procedure. Other documents were skipped by the importer. The test uses
synthetic company facts and is not an independent model benchmark.

The first monitored attempt stopped at 90.9% system RAM while loading
the original model shards. The retry used the existing losslessly
resharded local base and the unchanged V5 adapter. It exited successfully.
The monitor sampled a maximum of 78.3% RAM, 47°C GPU temperature and
3,646 MiB total VRAM. It recorded 18 samples at five-second intervals.
No user applications were closed.

The test used cached MiniLM embeddings and local NF4 generation.
Reranking was disabled in this particular browser flow. The separate live
reranker check documents its behavior. The monitor and browser logs remain
local under `%LOCALAPPDATA%/TenderAI-final-rehearsal/`.

## Repeat locally

Use the Windows setup in [Demo instructions](../DEMO.md). For a machine
with the already verified losslessly resharded base, set the following
variables in the terminal that launches Streamlit. The folder must retain
the pinned revision name. Use the authorized local V5 adapter.

```powershell
$env:TENDERAI_BASE_MODEL = 'C:\\path\\to\\sharded\\aa8e72537993ba99e69dfaafa59ed015b17504d1'
$env:TENDERAI_ADAPTER = 'C:\\path\\to\\authorized-v5-adapter'
python -m streamlit run app/main.py
```

Choose the local CUDA NF4 and F options after configuring the app.
The browser smoke script additionally needs the environment variables
documented at its top and a fresh empty test directory. It launches an
isolated headless Chrome session and test database. Use the existing
resource monitor for GPU runs and leave at least 30 GB free.

In the separate reranking check, page 41 of EUSPA explicitly requests
exactly two software development project references in the past three
years. The cross-encoder placed page 41 first. This verifies one relevant
retrieval result, and the generated answer's semantic correctness was not
independently scored.
