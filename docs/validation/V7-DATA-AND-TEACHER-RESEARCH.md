# V7 data preparation and research

## Scope

The V7 hard corpus is synthetic and was generated without real tender text. The
diagnostic set uses separately authored templates and is reserved for a single
post-training diagnostic. Neither set supplies human-reviewed real examples.
Keep generated JSONL files outside the repository.

## Synthetic evidence

The hard corpus contains 700 rows in 300 contrast groups. Numeric operators,
logic, time windows and misleading negatives have 100 rows each. Conditional,
scope, financial and table/prose families have 75 rows each. The audit checked
schema, group contrasts, literal values and exact normalized overlap against
2,686 prior rows. It reported zero errors. The SHA-256 is
`0d20afa7879cbd01f77bd94f486104175e5a617af1e6c0cc7cea94adfe712f0a`.
An independent agent also checked the semantic rules. Repeated templates
remain a limitation, especially for certification domain context.

The separate diagnostic contains 48 rows in 24 contrast groups, six per
family. Its SHA-256 is
`bc31212300e602d9b8c870dfe7cc1dd677b5d733884adaaf45d3c3c7a29dea0c`.
Independent review found no schema or semantic blockers. Exact normalized
overlap was zero against the hard corpus, V5 train/validation/test and the 95
recovered excerpts. This does not establish semantic independence or real-world
generalization. Keep it out of training and checkpoint selection.

Generate both files into a new directory outside the checkout with
`python -m finetune.synthetic_v7 --out <path>` and
`python -m finetune.diagnostic_v7 --out <path>`. The unit checks run with
`python -m unittest tests.test_synthetic_v7 -v`.

## Real-source context

Context recovery matched 95 of 95 draft excerpts to their hashed PDF pages.
Eleven prior suggestions received independent AI context notes. Several need
consortium scope, evidence-stage distinctions or a domain qualifier. The
53 context/incomplete cases received provisional AI context flags. Twenty
concern financial scope or thresholds, five technical qualifiers, seven layout
or evidence, and 21 legal or submission conditions. Examples include broken
OCR amounts, per-lot tables, each-year versus average thresholds, and a
subcontractor declaration conditional on a share above 20 percent. These flags
identify issues for review and do not establish final targets. The other 31
drafts remain unreviewed. Recovered context and AI notes are stored locally
outside Git. No record was approved for training.

Five fresh specifications have distinct procedure identifiers and no matching
PDF hashes in the previous 40-document manifest. The public source links are
available for independent inspection.

| Procedure | Pages | Source |
| --- | ---: | --- |
| EUSPA/OP/18/26 | 54 | [EUSPA specifications](https://www.euspa.europa.eu/sites/default/files/documents/EUSPA-OP-18-26%20Annex%20I%20-%20Tender%20Specifications%20after%20Corrigendum%202.pdf) |
| EUSPA/OP/14/25 | 86 | [EUSPA specifications](https://www.euspa.europa.eu/sites/default/files/documents/EUSPA-OP-14-25%20Annex%20I%20-%20Tender%20Specifications_29102025.pdf) |
| EUSPA/OP/16/25 | 68 | [EUSPA specifications](https://www.euspa.europa.eu/sites/default/files/documents/Annex%20I-%20EUSPA-OP-16-25%20TenderSpecifications_V1.pdf) |
| 14.ESI.OP.101 | 64 | [EDA specifications](https://eda.europa.eu/docs/default-source/procurement-library/14-esi-op-101-tender-specifications-updated-dates.pdf) |
| 26.RTI.OP.102 | 54 | [Commission specifications](https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/tender-details/docs/6ce98666-08a8-4356-a12c-703aca600b51-CN/Tender%20Specifications%2026.RTI.OP.102_V1.pdf) |

Each contains selection-related keyword pages. This is a screening signal and
does not establish the number of usable examples. Public access alone does not
establish reuse rights. All five remain quarantined with rights unverified and
zero training eligibility. The local inventory records hashes and page hits.
Six downloaded files matched prior hashes. One additional revision belonged
to an existing procedure. One public council instruction PDF had no matching
selection keywords. No human
review or 50–100 eligible examples has been established.

## Teacher and distillation research

Synthetic data can help construct controlled contrasts, but results depend on
the generation and verification method. [Kazdan and colleagues](https://proceedings.mlr.press/v267/kazdan25a.html)
study limitations of replacing real data with synthetic data. [How to Synthesize
Text Data](https://arxiv.org/abs/2412.14689) examines synthetic text generation
strategies. These studies do not establish a performance gain for TenderAI.

The current corpus uses deterministic authored labels and independent rule and
semantic checks. A future teacher proposal must retain source evidence and
uncertainty, and real examples require human review. No external teacher calls
or distillation training were performed in this data-preparation task.
