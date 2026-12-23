# V10 QA regression and decision

The local monitored run completed with exit code 0. It compared the frozen
V10 direct draft and verification path against cached C+ answers on 110
previous questions. The separate 30-question holdout is reported in the
[holdout protocol](V10-QA-HOLDOUT-PROTOCOL.md) and its source-grade report.
No application default was changed.

## Strict source grading

| Set and method | Complete | Partial | Wrong | Abstained |
| --- | ---: | ---: | ---: | ---: |
| Previous 80, C+ | 63 | 11 | 1 | 5 |
| Previous 80, V10 | 4 | 2 | 0 | 74 |
| Previous 30, C+ | 11 | 4 | 4 | 11 |
| Previous 30, V10 | 2 | 0 | 2 | 26 |
| All 110, C+ | 74 | 15 | 5 | 16 |
| All 110, V10 | 6 | 2 | 2 | 100 |

The previous 80 V10 answers were source-graded in two slices. The two
partial answers omitted details from the full reference. In the previous
30, a generic liability statement did not identify the requested limits.
Another answer acknowledged the possibility of justified noncompliance
without describing the requested alternative drafting. The two complete
answers addressed the safety plan and competitive tendering definition.
These are source comparisons, not independent human approvals.

## Holdout decision

On the separate 30 cases, strict C+ scored 16 complete, 2 partial, 4 wrong
and 8 abstentions. V10 scored 2 complete, 1 partial, 0 wrong and 27
abstentions. The base-direct control scored 7 complete, 3 partial, 0 wrong
and 20 abstentions. The control uses the same direct generation and
verification path with the adapter disabled. The C+ comparison also changes
the answering method, so it cannot isolate the adapter effect.

The strict complete-answer delta for V10 against C+ was -14. Physical
source-page Hit@5 was 29/30. The agreed gates for 23 complete, at most four
abstentions and an improvement of three complete answers failed. The
wrong-answer and retrieval gates passed. The zero observed V10 wrong answers
come with very low coverage. Do not integrate this pilot as the default.

## Abstention diagnosis

All 27 holdout V10 abstentions occurred during draft validation. Nine
quotations lacked complete sentence boundaries, seven drafts were invalid
JSON, six quotations were not found on the cited page, three had no usable
quotations, one had an invalid answer and one lacked question anchors. The
verifier accepted all three valid drafts.

All 100 regression abstentions also occurred during draft validation. There
were 37 missing quotations on cited pages, 24 incomplete sentences, 21 cases
with no usable quotations, 15 invalid JSON responses, one invalid structure and
two missing question anchors. The verifier added no rejections. These checks
measure output format and attribution constraints as well as answer generation.
They do not reveal how many rejected drafts were substantively correct.

## Reproducibility and limits

The local run took 1,631.344 seconds. It used one shared NF4 base and V10
adapter, procedure-scoped hybrid retrieval, parent context, focus, five hits
and reranking off. CPU preflight verified the 140 routes. The 80 legacy
cached baselines expose page order only, with current source-scoped retrieval
checked separately. The remaining 30 cached baselines also exposed document
hashes. No reference answers were supplied to generation.

The monitor sampled 68°C maximum GPU temperature, 3,604 MiB maximum VRAM,
74.4% maximum RAM and 102,787,072,000 bytes minimum free disk. No stop
condition was recorded. The local `run.json` records output, routing and
prepared-input hashes.

| Local output | SHA-256 |
| --- | --- |
| holdout.jsonl | `f150189805bd228738c8ecdda3e844cebeb896fe6fa797f97d2d63a983d4bfcd` |
| regression_old.jsonl | `da884c6406a9a12de4d1d48ca664078998107cef5e25fedb1fea7a665e174d33` |
| regression_new.jsonl | `02641a82b1656a1cad66fe10258cfa51d6fb849706b0c726229e81d0106bed4c` |

The files remain under `%LOCALAPPDATA%/TenderAI-v10-evaluation/results`.
The pilot used 111 unreviewed training rows across four procedures and
12 unreviewed validation rows from one other procedure. Validation had no
negative cases. Training loss and nonzero adapter weights establish that
optimization ran, not that the resulting QA is reliable. Future evaluation
needs better source-complete targets and more diverse validation procedures.
