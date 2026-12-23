# Three-procedure blind 30 protocol

This is a local, machine-drafted English QA evaluation. Thirty questions were frozen before inference, ten per procedure. A separate agent checked source pages, hashes and novelty against earlier evaluation questions. This review is technical and does not confer human verification. The question manifest contains no answer key. The key stays local and is unavailable to inference.

## Sources

| Procedure and version | PDF SHA-256 |
| --- | --- |
| [EUSPA/OP/19/24, Corrigendum 2](https://www.euspa.europa.eu/sites/default/files/documents/EUSPA-OP-19-24%20Annex%20I%20-%20Tender%20Specifications_UPDATED%20Corr.2.pdf) | `05e6be1b82717e2156a512d56c49c891a70a0485386a1b266b8fd2c6036142f3` |
| [EUSPA/OP/02/25, issue 1 rev 0](https://www.euspa.europa.eu/sites/default/files/documents/EUSPA-OP-02-25%20-%20Annex%20I%20-%20Tender%20Specifications.pdf) | `efb15170c9702e32324f281bca1ed000e9d294dc4227df7089595469a093a4d7` |
| [EUSPA/OP/04/25, Corrigendum 2](https://www.euspa.europa.eu/sites/default/files/documents/Annex%20I%20-%20Tender%20Specifications_after%20Corrigendum%202_V1.pdf) | `12e49df2b1c4b6ab3517dee1710af6dd4fe201d44865ddf702b8d07f4cc2a831` |

Source credit belongs to © EUSPA. The [EUSPA copyright notice](https://www.euspa.europa.eu/copyright-notice) permits reuse subject to exceptions, including third-party material. The audit found no conflicting PDF notice. Only textual procurement provisions were used. No PDFs or private keys are committed. The 04/25 source is the historical Corrigendum 2, not the later Corrigendum 4. Results must be attributed to the frozen version.

## Freeze and grading

The local directory is `TenderAI-new30-audit` under the local application-data directory. The frozen `questions-frozen.json` SHA-256 is `c3f5ff212b483cfe2f7aaf32c0cc36e64e18efad6be1077acdcd7ef874081f7b`. The separate `references-frozen-private.json` SHA-256 is `b9bc94dbfd616bc3d629761f7e6873997d3c59a63f434198b8122d0b2b455907`. Each key includes physical PDF page, source excerpt and expected answer. Source and question hashes were checked before release.

Build an isolated index from the three exact PDFs. Scope retrieval to the question's procedure and record the top five pages. Run only the locked C+ route using the pinned local base and existing monitored GPU process. Keep the answer key outside the inference process and freeze outputs before grading. Classify each response as complete, partial, wrong or abstained against the requested facts and cited page. Report counts over all 30, page recall at five, and source or scope ambiguities separately. Do not promote the set to a human-reviewed benchmark or use it for training.

This set broadens procedure coverage beyond the earlier five-procedure 80-question set. It is still small and limited to one agency. Earlier project probes used 04/25, so the audit excluded their direct question scopes. Novelty screening cannot prove absence of every semantic overlap.

## Observed result

The locked C+ run completed once on the isolated index. The output SHA-256 is `ac0046e344fd65bcdad59a1ad9d3c72daa7219defcd46915a0f3361cce59ba3f`. Two independent machine-assisted source grades agreed on the requested-scope totals below. These are provisional grades and have no human sign-off.

| Procedure | Complete | Partial | Wrong | Abstained | Gold page in top 5 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 19/24 Corr. 2 | 6 | 0 | 1 | 3 | 10/10 |
| 02/25 | 2 | 1 | 2 | 5 | 10/10 |
| 04/25 Corr. 2 | 5 | 1 | 1 | 3 | 9/10 |
| Total | 13 | 2 | 4 | 11 | 29/30 |

The strict full-key interpretation gives 11 complete and 4 partial, with the same wrong and abstained counts. Two keys contain facts beyond the questions’ requested scope, so the displayed table grades the requested facts. The source-page hit counts exact document SHA and physical PDF page among the first five retrieved hits. The only miss was `new-29`, whose gold page 59 was absent. Retrieval success alone did not ensure a correct answer. For example, `new-11` selected a general passage instead of the place of performance, and `new-16` returned a truncated definition.

The run took 141.89 seconds including ingestion, indexing and model loading. It made 13 generation calls with no recorded errors. Sampled peaks were 75.1% RAM, 64°C and 3,537 MiB VRAM. The local output and monitor are in `TenderAI-fresh-cplus` under the local application-data directory. No training or model promotion was performed.
