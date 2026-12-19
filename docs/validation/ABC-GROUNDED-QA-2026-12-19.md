# Grounded QA comparison and held-out evaluation

The frozen experimental module at `9333f51` was evaluated alongside the
existing answer path. A uses the existing selector, B uses validated verbatim
generation, and C keeps grounded A or falls back to validated B. All variants
shared the same procedure-scoped hybrid retrieval, parent context and focus,
k=5, reranking off, sharded V5 NF4 model and CPU MiniLM embeddings. There was
no training or change to application defaults.

## Selection on 50 previously inspected questions

| Variant | Complete | Partial | Wrong | Abstained |
|---|---:|---:|---:|---:|
| A | 35 | 5 | 1 | 9 |
| B | 5 | 2 | 1 | 42 |
| C | 38 | 5 | 1 | 6 |

The preset rule selected the highest strict complete count with at most 5%
wrong answers, then fewer wrong answers, fewer abstentions and A for a tie.
C was locked before the separate 30-question run. In the comparison, C retained
41 A answers, used B for 3 and abstained on 6. Rerun A matched all 50 prior
answers, insufficiency flags and retrieved page lists.

B completed blind-02, blind-06, blind-07, blind-08 and blind-16. It partially
answered blind-09 and blind-19. Its wrong answer on fresh-09 concerned a
different responsible party. C recovered blind-06, blind-07 and blind-16
from A's abstentions. Exact quotation checks can still accept a passage about
the wrong entity.

## Winner on 30 new questions

The locked C ran once on a separately frozen questions-only manifest. Both
source graders agreed on 17 complete, 5 partial, 0 wrong and 8 abstained under
strict scoring. The expected page appeared in the top five for 29 of 30
questions. The missed page was for an abstained question. C retained 21 A
answers, used B once and abstained 8 times.

Under the narrower requested-scope interpretation, the counts were 21 complete,
1 partial, 0 wrong and 8 abstained. Questions 06, 09, 18 and 27 omitted ancillary
details from the strict key. For 27, the answer explained how to mark and
justify confidentiality, while the key also required the rule about blanket
statements. The strict count remains the primary result.
The sample is small and shares source procedures with development. It cannot
establish performance on arbitrary tenders.

## Evidence

Both monitored jobs exited successfully. The comparison sampled at most 75.1%
RAM, 67°C GPU and 3,759 MiB VRAM, with 96,184,438,784 bytes minimum free disk.
The winner sampled at most 75.1% RAM, 68°C GPU and 3,759 MiB VRAM, with
96,149,692,416 bytes minimum free disk. No uncaught generation errors appeared
in the job logs. The harness did not separately count handled generation
exceptions for abstentions. Code hashes matched before and after each run.

CPU regression ran 416 tests with 3 skipped and no failures. Task validation
reported 38 tasks, 14 requirements and 0 errors.

Local artifacts are under `%LOCALAPPDATA%/TenderAI-abc-evaluation`.
Comparison output SHA-256 values are
`a9562aa6faecf9317b90aa342707f00894601f397e25914c49d3cdb19aeca8d6` (A),
`edac695da4572044434c37f5372253662652cbb253e3be017249bcf062792525` (B), and
`db0ee3d068798beee65a543c9c62ef9244fecf6055ff37f1ab0c6c459ff1b9ec` (C).
The winner result SHA-256 is
`fd46079a3fcf1a39a9f5d01ef17ac09e5102fa28efac960c5a3c63deaa1343c5`.
The winner question manifest SHA-256 is
`bea6d33af7b7fa76b1890ca7cf77839f225f507c484a79133625ce3bba1fdcac`.
