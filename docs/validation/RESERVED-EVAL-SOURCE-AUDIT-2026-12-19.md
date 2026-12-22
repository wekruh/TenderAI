# Reserved evaluation proposals source audit

The frozen v4 proposals remain quarantined. They are candidate labels, not
human-verified gold. No model scoring or training was performed.

## Checks

- Checked all 32 source PDF SHA-256 values and page text against the local
  originals with pypdf. All match after whitespace removal. Several PDF text
  extractions split words or hyphenate across lines, so this is not a claim of
  literal visual equivalence.
- The proposals cover five procedures. Rows 1/22 and 16/17 have high lexical
  overlap according to the frozen screening report. Keep procedures and related
  templates together. The earlier screen found no prior-corpus containment
  above 0.8. This cannot rule out semantic overlap or prior exposure.
- Individual rights clearance remains pending. The
  [EUSPA notice](https://www.euspa.europa.eu/copyright-notice) requires
  attribution and excludes third-party material and logos.
  [EDA](https://eda.europa.eu/Disclaimer-Legal) generally permits reproduction
  with acknowledgement subject to specific restrictions.
  [Commission terms](https://commission.europa.eu/legal-notice_en) generally
  license EU-owned content under CC BY 4.0 unless otherwise indicated.
  Verify the exact document and any third-party content before redistribution.

## Source-specific notice mapping

| Procedure | Rows | Notice and remaining check |
|---|---:|---|
| EUSPA-OP-18-26 | 6 | EUSPA attribution required, third-party content excluded. |
| EUSPA/OP/14/25 | 6 | EUSPA notice. Preserve source and attribution. |
| EUSPA/OP/16/25 | 6 | EUSPA notice. Check annexes and third-party rights separately. |
| 14.ESI.OP.101 | 6 | EDA acknowledgement required unless specific terms apply. |
| 26.RTI.OP.102 | 8 | Commission EU-owned content generally CC BY 4.0. Check document-specific exceptions. |

The notices were checked on 19 December 2026. They provide general reuse
terms. No document-specific clearance or human label approval is recorded.
The project's [data access rules](../DATA_ACCESS.md) prohibit training on
AI-labelled demo rows. These separate reserved proposals remain evaluation-only.
If scored with user authorization, label results exploratory and conditional on
unreviewed proposed references. Do not promote them to official benchmark
results or use them to choose training checkpoints. Keep the original frozen
references and report disputed interpretations separately.

## Review path

The local file `%LOCALAPPDATA%/TenderAI-v7-data/reserved-eval-review-tr-audit.csv`
contains the 32 source links, proposed labels, Turkish review notes and blank
human decision fields. Review each against the linked page and surrounding
sections. Record corrections separately. The frozen v4 files were not changed.
The notes identify possible omissions, not adjudicated reference corrections.

Examples needing attention include the pooled worker count in row 4, the
role headings on the preceding page for rows 10-12, the lot-specific evidence
counts in rows 16-17, and the additional knowledge requirement in row 24.
Rows 26-27 must be interpreted together across pages. Rows 31-32 omit
subsequent role requirements if treated as complete answers.

The local notes are not a substitute for independent human review. Five
procedures are too few for a broad generalization claim. Retain the frozen
proposal and source hashes when adjudicating labels.
