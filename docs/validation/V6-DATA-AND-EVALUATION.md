# V6 data and evaluation

## V6-A technical audit

The independent CPU audit reproduced the released corpus from the
generator and verified manifest, generator and legacy training hashes.
The release contains 2,500 training rows and 100 validation rows.
All targets passed schema validation. Maximum pinned Qwen chat-template
lengths were 595 and 527 tokens respectively, below the 1,536 limit.
Normalized exact overlap was zero between train and validation and
between new rows and the historical synthetic validation/test and real
development excerpts checked.

One generated example per family and the template logic were inspected
for correspondence between text and target. This is a technical spot
check, not independent human approval of all labels. The legacy rows
have incomplete procedure metadata. Template families and paraphrase
patterns can still overlap semantically. The validation set holds out
four new families from the new training rows, but not necessarily from
the legacy corpus. No claim of full procedure independence is made.

Run `scripts/audit_v6_synthetic.py` with the local corpus, pinned
tokenizer snapshot, original V4 data directory and a new output file.
The detailed report is stored locally as
`%LOCALAPPDATA%/TenderAI-v5/v6-independent-provenance-audit.json`.

## V6-B source assessment

No inspected source currently supplies compatible English,
human-reviewed tender requirement expressions with the necessary
provenance for direct supervised V6-B training.

| Source | Evidence and limitation |
|---|---|
| [ACORD](https://huggingface.co/datasets/theatticusproject/acord) | CC BY 4.0, expert-rated English commercial contract clause retrieval pairs. Ratings do not provide tender requirement expressions. |
| [BidCorpus](https://huggingface.co/datasets/tcepi/bidCorpus) | Dataset card lists Apache 2.0. Portuguese procurement text with classification and NER tasks. The [paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC11715116/) describes a mixture of human annotation and weak supervision. Not compatible English expression labels. |
| [OIE4PA](https://doi.org/10.1007/s10844-023-00814-z) | Reports 2,000 Italian tender triples annotated by two experts. Triple labels are not the extraction schema and dataset reuse terms remain unconfirmed. |
| [TED open data](https://ted.europa.eu/en/simap/developers-corner-for-reusers) | Official notice data and APIs are available. Notice fields do not provide human-reviewed expression labels. |

Do not convert these labels into approved requirement expressions.
Source-specific rights, language, provenance and independent review
must be established before any V6-B training export.
