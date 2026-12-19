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
