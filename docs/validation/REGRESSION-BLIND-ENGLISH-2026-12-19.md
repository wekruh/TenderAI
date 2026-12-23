# English regression and blind evaluation

The frozen answer logic at commit `42de5a6` was evaluated in two monitored
loads. Both used the same sharded V5 NF4 model, MiniLM CPU embeddings,
procedure-scoped hybrid retrieval, parent context and focus on, k=5 and
reranking off. No reference answers were supplied to the inference harness.
Code hashes matched before and after each run and across runs. The pinned
base files, adapter, source hashes and original index were checked.

## Regression

The 30-question regression reused the earlier ten and twenty questions.
Source review found 28 complete and 2 partial answers, with no wrong answers
or abstentions. The original ten answers were unchanged. The two partial
answers omitted responsibility and validity details respectively. These
questions were previously inspected during development.

## Blind evaluation

The separate 20-question manifest was run once after regression review.
The grader reported all 20 expected source pages in the top five. All 11
answer citations matched the reference pages. Two scoring interpretations
were recorded.

| Scoring | Complete | Partial | Wrong | Abstained |
|---|---:|---:|---:|---:|
| Strict reference key | 7 | 3 | 1 | 9 |
| Requested scope | 8 | 2 | 1 | 9 |

For blind-09, the answer correctly stated one tender per lot for the named
roles. The strict key also required the consequence of multiple submissions,
which the question did not request. Blind-05 omitted the initial framework
term, blind-19 omitted the authorised signature/name, and blind-04 omitted
the lower-price tiebreak. Source retrieval alone did not ensure a complete
or correct answer. This is a small evaluation over shared source documents.

## Evidence

Both jobs exited successfully. Regression sampled at most 73.4% RAM and
43°C GPU; blind sampled at most 73.3% RAM and 49°C GPU. Both peaked at
3,759 MiB VRAM. The minimum sampled disk space was 96,788,635,648 bytes
for regression and 96,773,718,016 bytes for blind. CPU regression ran 408
tests with 3 skipped and no failures. The task validator reported 38 tasks,
14 requirements and 0 errors.

Local outputs, telemetry and before/after hashes are under
`%LOCALAPPDATA%/TenderAI-regression-blind-rehearsal`.
Regression result SHA-256
`314271e0db12caa32e71ff2f2df438d04a651ff241b0a4af5f6befc8c7ca9302`.
Blind result SHA-256
`9bbe532a920dba2d2bb2734f5cea979a4abf6178f8ffa4a7769570508bf105d3`.
Blind question SHA-256
`ca0c04ccf219458f2538cc6c1c1312aa21da4c37eab3f9f5c2bfffd9ef74b40a`.
No training took place in these runs.
