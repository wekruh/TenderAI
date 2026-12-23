# Stage 3 reranker diagnostic

Date 2026-12-20. Frozen 30-question development set from V10 holdout records.
References are used only for scoring. This is a CPU page-text experiment using
the local cross-encoder/ms-marco-MiniLM-L-6-v2 snapshot, max length 256,
batch size 4. Input ordering comes from recorded retrieval, with full page
text reconstructed from the read-only SQLite store. It is not an end-to-end
measurement of the application's chunk reranker. The original cached hits
contain only document ID and page. The page-based quote metric checks whether
the reference quote occurs on the ranked page, and therefore cannot measure
within-page passage selection.

| Metric | Before | After |
|---|---:|---:|
| Hit@1 | 27/30 | 21/30 |
| Hit@3 | 29/30 | 25/30 |
| Hit@5 | 29/30 | 29/30 |
| MRR | 0.9278 | 0.7800 |

Both page and quote-on-page metrics agree. At rank 1, 2 questions improved
and 8 regressed. Mean scoring time was 0.295 seconds per question, excluding
model loading. This does not establish downstream answer accuracy. Do not
enable reranking by default on this evidence.

## Reproduction

Use the local V5 Python environment and add the existing
`%LOCALAPPDATA%/TenderAI-retrieval-deps` directory to PYTHONPATH. Set
HF_HUB_OFFLINE and TRANSFORMERS_OFFLINE to 1. Run
`python -m unittest discover -s tests -p test_stage3_rank.py` (3 passed).
The monitored worker command was
`python scripts/stage3_rank.py --model <local-cross-encoder-snapshot> --output <local-private-output.json>`.
The successful run used scripts/monitor_gpu_job.py with a 15-minute deadline,
strict RAM >=90%, GPU >=85 C, and a 35 GiB disk reserve. Peak RAM 56%;
the model ran on CPU. Raw results and monitor log remain under
`%LOCALAPPDATA%/TenderAI-stage1` as rank-results.json and rank-monitor-3.jsonl.
Earlier attempts failed before scoring due to missing dependency path,
existing log, and unsupported predict argument. These were corrected before
the successful run. No model download, training or application default change.

## Application chunk comparison

An additional monitored CPU run called the real `Search.search` twice per
question, with identical focused hybrid settings and procedure scope. Chroma
was copied into a temporary directory, and SQLite was opened read-only.
Both the embedding and cross-encoder snapshots were local. The original
index was untouched. Quote coverage requires the entire normalized reference
quote to occur in the returned chunk text on the correct page. It can miss
semantically sufficient chunks with different boundaries.

| Metric | Without reranking | With reranking |
|---|---:|---:|
| Page Hit@1 | 27/30 | 25/30 |
| Page Hit@3 | 29/30 | 26/30 |
| Page Hit@5 | 29/30 | 27/30 |
| Page MRR | 0.9278 | 0.8511 |
| Quote Hit@1 | 22/30 | 21/30 |
| Quote Hit@3 | 24/30 | 21/30 |
| Quote Hit@5 | 24/30 | 22/30 |
| Quote MRR | 0.7611 | 0.7067 |

Mean end-to-end search time was 0.081 s without and 1.654 s with
reranking, measured in this order on CPU. Peak monitored RAM was 56.2%.
The reranker remains disabled by default. These reused development questions
do not establish generalization.

Run `python scripts/stage3_chunk_rank.py --embed <local-embedding-snapshot>
--rank <local-cross-encoder-snapshot> --output <private-output.json>` with
the local submission-check Python environment, offline model access and
the monitored launcher used above. The private results and monitoring log
are `chunk-rank-results.json` and `chunk-rank-monitor.jsonl` under
`%LOCALAPPDATA%/TenderAI-stage1`. The run exited successfully.
