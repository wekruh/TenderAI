# Windows offline demo

For a step-by-step install on a new Windows PC (one-command installer, assets zip, troubleshooting), see [Teammate setup](TEAMMATE_SETUP.md).

`scripts/start_demo.ps1` uses local model and embedding assets and sets Hugging Face/Transformers offline mode. This does not block the live TED API request; TED search still needs internet. Run the launcher from the repository root. It uses the persistent default state `%LOCALAPPDATA%\TenderAI-live-demo-state`, seeded from the local rehearsal copy only when that state folder is absent. See [Demo instructions](DEMO.md) for reset and launcher details.

The full launcher requires the local Python environment, CUDA, pinned resharded Qwen2.5-3B base, V5 adapter, cached MiniLM embedding snapshot and cross-encoder. It checks local assets and resource headroom; the monitored run stops below 1 GiB available RAM, or at high commit, GPU temperature or low disk reserve. Stop with Ctrl+C; the monitor also limits the run to four hours.

For the CPU backup, run `scripts/start_demo.ps1 -Cpu`. This selects CPU and scoped-only behavior, so it is slower and does not provide the normal generated answer. The separate read-only lexical fallback is available through `scripts/launch_offline_demo.py --state <state-directory> --backup`; it needs an existing `data/processed/tenderai.sqlite`, shows local text/pages, and does not generate answers or establish eligibility. It has its own stricter RAM/disk guard. Use the same state directory selected by the launcher.

The local dataset and saved criteria are demonstration material. Draft requirements remain unreviewed; neither the backup search nor generated answers establish complete eligibility.

Use `START_DEMO.bat` for the presentation sidebar. Use `START_DEMO_TOOLS.bat` to also show Review, Company and scenario, and Upload document under Additional tools. Both launchers use the same saved state and accept `-Cpu` and `-Port 8502`. The PowerShell equivalent is `scripts/start_demo.ps1 -AdditionalTools`.
