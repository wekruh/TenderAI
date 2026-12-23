# V6 draft review preparation

## Outcome

The local review queue contains 13 unreviewed draft excerpts from seven
procedures. Five have a structured expression and eight leave the expression
unresolved for review. All 13 remain ineligible for training or evaluation.
No V6 training was run.

The queue is
`%LOCALAPPDATA%/TenderAI-v6-sources/review-candidates-v4.jsonl`
with SHA-256 `510ff8d266d647917caaf00600771485de5e352ba334a069f0bd10affbefbfc8`.
The previous queue had six similar excerpt pairs across tentative partitions.
The corrected queue groups similar excerpts and their source groups together,
keeping the more restrictive partition when groups merge. Five groups remain,
with seven train, five validation and one test draft in tentative partitions.
These counts are for planning and are insufficient for independent evaluation.
The source group and original partition are preserved for merged groups.

## Rights and provenance

All 31 new PDFs were scanned for explicit reuse and copyright markers.
The text scan found none of the selected markers. This cannot establish
absence of restrictions. The local `rights-research.jsonl` records a
general notice link for 17 sources and no verified notice for 14.
All 31 individual rights assessments remain unknown. The nine legacy files
also remain unapproved. Public access alone does not establish permission
for training or redistribution.

General notices include the [Commission](https://commission.europa.eu/legal-notice_en),
[EUSPA](https://www.euspa.europa.eu/copyright-notice),
[EFSA](https://www.efsa.europa.eu/en/legalnotice),
[EBA](https://eba.europa.eu/find-out-about-us/legal-notice),
[ECHA](https://echa.europa.eu/legal-notice),
[BEREC](https://www.berec.europa.eu/fr/node/26118),
[eu-LISA](https://www.eulisa.europa.eu/legal),
[CEPOL](https://www.cepol.europa.eu/legal-notice) and
[EMSA](https://www.emsa.europa.eu/disclaimer.html). Their terms have
attribution and document-specific exceptions. A host or website notice
does not establish rights for each tender or third-party material.
Check each document and intended use before any training or distribution.

## Checks

`scripts/draft_v6_candidates.py` uses narrow rules and leaves ambiguous
expressions unresolved. Drafts retain the source URL, hash, page, procedure,
and known lot/version information. No approval is inferred. The v4 check
confirmed all 13 source hashes, page excerpts and schema structures, and
found no cross-partition excerpt pairs with sequence similarity above 0.8.
The similarity screen is incomplete and does not detect all paraphrases.

`python -m unittest discover -s tests -p test_draft_v6_candidates.py -v`
passed four tests. PDF extraction emitted optional fontTools and malformed
dictionary warnings. Inspect original pages before deciding on labels.
See [source collection](V6-SOURCE-COLLECTION.md) and
[source preparation](V6-DATA-PREPARATION.md).
