# Experimental C+ browser check

The source-answer search and guided flow now offer an opt-in **Deneysel birleşik kaynak yanıtı (C+)**. Search requires the CUDA NF4 checkbox first. C+ uses the pinned, locally prepared base without an adapter, retrieves at most five hits, preserves a supported A answer, then tries B and a source-window fallback. Comparisons and multiple-procedure results keep the existing A path. This is an experimental source quotation, and matching a page does not establish full correctness or eligibility.

## Actual Chrome rehearsal

On 2026-12-19, installed Chrome ran headless against a local Streamlit server and a copy of the indexed state. The smoke test checked the rendered answer, source text and citation. The two questions came from the existing frozen evaluation, so this is a UI integration check, not a new blind score.

| Question | Rendered answer | Source | Route |
| --- | --- | --- | --- |
| May profit be applied to the subcontractors’ work share? | No profit is allowed on sub-contractors work share. | extra-2, page 61, procedure EUSPA/OP/16/25 | C+ source window |
| How can exceptional overtime for EUSPA staff be offset? | Working fewer hours on following days or taking a full or half day of recuperation, within the displayed source quotation. | EUSPA-OP-18-26, page 12 | A source selection retained |

The verified run took 33.5 seconds cold and 3.8 seconds warm, including browser interactions. Sampled peaks were 76.8% RAM, 54°C GPU temperature and 3,537 MiB VRAM. Minimum free disk was 96,048,914,432 bytes. The monitor exited successfully. Local evidence is in `TenderAI-c-ui-verified/browser/results.json` and `TenderAI-c-ui-verified/monitor.jsonl` under the local application-data directory. The source index and model are not included in the repository.

## Manual UI steps

1. Configure `TENDERAI_BASE_MODEL` to the verified local sharded base described in the low-memory preparation documentation. Set offline model loading and use the monitored launcher for GPU work.
2. In **Kaynaklı arama**, select the procedure, enter the question and click **Ara**. Keep hybrid search, parent context and focused retrieval enabled.
3. Enable **Bu kaynaklardan üretici yanıt oluştur**, **Yerel CUDA NF4 ile yanıt üret**, then **Deneysel birleşik kaynak yanıtı (C+)**. Click **Yanıt üret**.
4. Inspect the displayed route, answer, source context and matching citation. Review the cited page. The same opt-in is available in **Akış → 5. Soru** after selecting a procedure and searching.

## Rehearsal procedure

`scripts/smoke_combined_qa_browser.py` needs Playwright, a local Chrome executable, the prepared model and embedding snapshot, an indexed state copy and the frozen questions manifest containing `unseen-16` and `unseen-02`. It creates a new work directory and closes its own browser and server. Run it under `scripts/monitor_gpu_job.py` with a fresh log and a bounded duration. The monitor stops its owned job on GPU temperature at or above 85°C, RAM above 90%, missing telemetry, or disk at or below 35 GiB. The rehearsal additionally stopped at 90% RAM by wrapping `stop_reason`. Verify the prepared base files against `reshard_manifest.json` before loading. `combined_base` checks the pinned manifest hash and revision, while the preflight checks the individual files.

The verified run used `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, one CPU thread, CPU embeddings and CUDA NF4 for generation. No model training occurred. `PYTHONUTF8=1 CUDA_VISIBLE_DEVICES='' python -m unittest discover -s tests -q` ran 425 tests successfully with 3 skipped. The first Windows run omitted UTF-8 mode and encountered two text-decoding errors. Enabling UTF-8 resolved both.

For a fresh rehearsal, set the local model paths and use a new work directory and monitor log. In PowerShell, the monitored command has the following shape. Set `$python`, `$state`, `$questions`, `$work`, `$chrome` and `$log` to the local paths first.

```powershell
$env:PYTHONUTF8 = '1'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
# Set TENDERAI_BASE_MODEL and TENDERAI_EMBED_PATH to verified local directories.
& $python -c "import sys;sys.path.insert(0,'scripts');import monitor_gpu_job as m;original=m.stop_reason;m.stop_reason=lambda s,n:'system RAM' if s['ram_percent']>=90 else original(s,n);sys.exit(m.main())" --duration-minutes 10 --log $log --disk (Split-Path $log) -- $python scripts/smoke_combined_qa_browser.py --state $state --questions $questions --work $work --chrome $chrome
```
