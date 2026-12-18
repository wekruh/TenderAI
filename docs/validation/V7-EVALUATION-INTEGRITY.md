# V7 evaluation integrity

## Reserved PDF holdout

Five documents were reserved by procedure and SHA-256 using
`scripts/reserve_v7_heldout.py`. The local manifest is
`%LOCALAPPDATA%/TenderAI-v7-data/reserved-heldout.json`. All five
first-page identifiers and file hashes were checked. The inventory
reported no known procedure or hash duplicates.

| Procedure | File |
|---|---|
| EUSPA/OP/18/26 | EUSPA-OP-18-26.pdf |
| 14.ESI.OP.101 | EDA-ESI-OP-101.pdf |
| EUSPA/OP/14/25 | extra-1.pdf |
| EUSPA/OP/16/25 | extra-2.pdf |
| 26.RTI.OP.102 | 26.RTI.OP.102.pdf |

The documents had prior keyword scans. They are reserved for future
evaluation, with no gold labels or independent performance claim yet.
Rights remain unverified and training eligibility is false. A future
review must check revisions, related procedures and source permissions.

## Previously inspected development references

These checks are source comparisons. The references were already seen,
so this is not a blind adjudication. No references were edited.

| Case and page | Source finding | Review question |
|---|---|---|
| euspa_t6, EUSPA_OP_04_25 p41 | Source says exactly two software development projects in a leading role over three years. | Reference uses ge. Confirm intended interpretation with a reviewer. |
| hpc_eu_team, EuroHPC_admin p18 | Source describes at least one operational team located in EU and EFTA. | Reference null does not represent the location constraint. Schema coverage is limited. |
| eacea_senior, EACEA_2024_OP_0003 p130 | Seven years for Senior profiles, unless the profile description specifies otherwise. | Reference omits the exception. |
| ec_parf, EC_OP_2024_OP_0024 p21 | Three to five Project Activity Reference Forms, including activity references. | Reference models minimum three similar projects only. Confirm mapping and upper bound. |
| ec_patch, EC_OP_2024_OP_0024 p52 | Thirty days, with immediate action for emerging threats. | Reference omits the exception. |
| ec_lang_b2 / ec_lang_c1, EC_OP_2024_OP_0024 pp162 / 164 | English B2 / C1 appear under User Interface Designer / Cloud Expert profiles. | Reference has language but no role. Check whether exact level or minimum is intended. |

The source files match the project manifest hashes. These findings
identify possible annotation limitations, not approved corrections.
The source PDF may contain further qualifications outside the excerpt.

## Independent AI suggestions

The UK notice batch contains 38 snippets. A second set of suggestions
was prepared from source text without access to the collector's labels.
Partial mappings and unresolved cases are explicitly marked. These
suggestions are not human-reviewed labels and are ineligible for training.
The local queue and suggestions are under
`%LOCALAPPDATA%/TenderAI-v7-data`. UK notices have release IDs and JSON
pointers instead of PDF page numbers. Preserve the source version and
lot where available. Independent AI agreement cannot establish truth.

A second UK batch contained 150 snippets from 120 distinct OCIDs.
A deterministic spread of 20 OCIDs excluded the first batch's OCIDs.
The source archive and sample were kept local. Independent suggestions
were prepared without viewing the other labeler's outputs. All remain
partial or unresolved and unapproved. This is a notice-text study,
not a PDF-based benchmark.
