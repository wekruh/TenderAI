# Qwen3 base comparison and draft coverage

The pinned [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B) base
was selected for an initial 4-bit inference check on the 8 GiB GPU.
The [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) and
[Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct)
cards were inspected without downloading those models. Larger weights
leave less memory headroom. The selected revision was
`1cfa9a7208912126459214e8b04321603b3df60c`. The first download
encountered DNS and connection resets. A single-worker anonymous
resumable download succeeded.

The benchmark used NF4 double quantization, greedy decoding, thinking
disabled, and the same two-stage constrained F procedure on the 22
inspected development excerpts. The base model has no V5 adapter.
Core F1 was 35.29%, precision 30.00%, recall 42.86%, exact match 4.55%,
schema validity 100%, and field F1 62.75%. V5 F scored 71.11% Core F1
on the same excerpts. This comparison changes both the base model and
fine-tuning status, so it cannot isolate model capacity. No new training
was performed. Keep V5 F as the current development candidate.

The monitored run exited successfully. Sampled peaks were 64°C,
3,628 MiB device memory and 70.1% system RAM. PyTorch peak allocated
memory was 2,870,274,048 bytes. Local evidence resides under
`%LOCALAPPDATA%/TenderAI-v5/qwen3-4b-F` and
`qwen3-4b-monitor.jsonl`.

## Draft coverage

The earlier 13 drafts were constrained by screened document groups,
selected pages, narrow phrasing rules and explicit modal requirements.
`python -m scripts.inspect_v6_coverage` broadens retrieval to
additional topics and unresolved suggestions on the same screened pages.
The local run examined 106 screened pages in 17 documents (343 pages
total) and queued 95 potential excerpts. These are retrieval candidates
with unknown rights and no approval. They are not verified labels.
The review UI loaded all 95 with source hash and page checks. Broad
retrieval can include irrelevant statements, incomplete context and
duplicate meaning. Recheck grouping, rights and source evidence before
any use. Unscreened pages have not been cleared for draft generation.

The commands require an audit, manifest, and new output paths outside
the repository. No PDF, draft queue, model weight or raw prediction
is committed. Three targeted coverage tests passed.
