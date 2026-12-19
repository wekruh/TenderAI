# Windows offline demo

The launcher uses local assets only. Run it from an activated project
environment with the model, CUDA, bitsandbytes, xgrammar, Streamlit,
sentence-transformers, Chroma, psutil and rank-bm25 dependencies installed.
See [Demo instructions](DEMO.md) for installation. The full mode requires
the verified resharded Qwen2.5-3B base, the V5 adapter and a cached MiniLM
embedding snapshot. These are not included in Git.

Use an isolated demo state directory containing
`data/processed/tenderai.sqlite` and
`data/processed/chroma/chroma.sqlite3`. Prepare it from a stopped,
locally bootstrapped instance with the matching Chroma index. Copy the
whole `data/processed` directory into a dedicated demo folder so the
application can write without changing the original database. Ensure the
copy contains only data suitable for demonstration.

Set the paths to the actual local assets in PowerShell. The following
paths illustrate the verified local setup used for the rehearsal.

```powershell
$state = "$env:LOCALAPPDATA\TenderAI-final-rehearsal\demo-state"
$base = "$env:LOCALAPPDATA\TenderAI-v8\sharded\aa8e72537993ba99e69dfaafa59ed015b17504d1"
$adapter = "$env:LOCALAPPDATA\TenderAI-v5\full-retry\adapter"
$embedding = "$env:LOCALAPPDATA\TenderAI-retrieval-models\models--sentence-transformers--all-MiniLM-L6-v2\snapshots\1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
python scripts/launch_offline_demo.py --state $state --base $base --adapter $adapter --embedding $embedding
```

Open the loopback URL printed by Streamlit. Ask questions in English,
for example “What minimum yearly turnover is required?” Select the
corresponding procedure. The launcher checks local assets and resource
headroom and monitors its own process. Stop with Ctrl+C. It stops after
four hours at most. If the resource guard stops it, use the backup mode.

```powershell
python scripts/launch_offline_demo.py --state $state --backup
```

Backup mode searches the local SQLite chunks read-only and shows source
text and page numbers. It does not generate answers or establish
eligibility. It requires no GPU or model files. The backup was tested
against the same isolated demo database with an English search.

The separate browser rehearsal tested PDF upload, cited QA, V5/F and
synthetic company/Growth display. See
[rehearsal evidence](validation/FINAL-BROWSER-REHEARSAL-2026-12-19.md).
The ten English QA probes used the five locally reserved documents with
procedure-scoped hybrid retrieval, reranking off and the same V5 NF4
loader. Their independent review is recorded separately.
