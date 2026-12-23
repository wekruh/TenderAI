# Paired English QA rerun

The same ten English questions were run against the same five local PDFs
using the V5 NF4 model and the verified sharded base. Both new variants
used procedure-scoped hybrid retrieval, parent context, k=5 and reranking
off. The updated answer logic was identical in both. Only the focus option
differed. The UI defaults to focus on when parent context is enabled.
No reference answers were supplied to retrieval or generation.

Independent source review classified the outputs as follows.

| Run | Complete | Partial | Wrong | Abstain |
|---|---:|---:|---:|---:|
| Original run | 4 | 1 | 1 | 4 |
| Updated answer, focus off | 5 | 1 | 1 | 3 |
| Updated answer, focus on | 5 | 1 | 0 | 4 |

With focus on, demo-08 retrieved the company experience passage on page 56.
The unfocused result cited a staff profile on page 23. Both new variants
missed the five-year qualifier in demo-03. Focus on abstained on demo-02,
which the unfocused variant answered completely. These ten questions were
already inspected during development and do not constitute an independent
test of generalization.

The monitored runs exited successfully. Focus off sampled at most 71.7%
RAM, 38°C and 3,759 MiB VRAM. Focus on sampled at most 70.1% RAM, 41°C and
3,511 MiB VRAM. The source hashes were checked before running. Outputs and
monitor logs remain local under `%LOCALAPPDATA%/TenderAI-final-rehearsal`.
The prior output was retained. No model training or default changes occurred.

## Final bounded rerun

After the final answer-selection correction, the same ten English questions
were run once with the UI settings (procedure-scoped hybrid retrieval, parent
context and focus on, k=5, reranking off). The V5 NF4 sharded model and five
source PDFs were unchanged. No reference answers were passed to the app.
The process exited successfully. Independent source comparison by the QA
agent found 10 complete, 0 partial, 0 wrong and 0 abstentions. Demo-25 retained
an OCR spelling artifact and a stray section number while conveying the
amount and period correctly.

Six monitor samples recorded at most 71.8% RAM, 39°C GPU temperature and
3,759 MiB VRAM. Minimum sampled free disk space was 98,368,733,184 bytes.
The monitor covered approximately 21 seconds between first and last samples.
Results and logs are under `%LOCALAPPDATA%/TenderAI-final-rehearsal` in
`qa-final-results.json` and `qa-final-monitor.jsonl`. The local quick guide
was updated to the measured settings and five source-checked questions.

These questions were repeatedly examined during development. This is a
rehearsal result and cannot establish accuracy on unseen procedures or
independent human approval. No further variant was tested.

CPU regression after the final correction ran `python -m unittest discover -s tests`
with 403 tests, 3 skipped and no failures. `python scripts/validate_tasks.py`
reported 38 tasks, 14 requirements and 0 errors.
