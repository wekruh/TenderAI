# Source reconciliation — technical proposals, 2026-12-16

The local PDF pages and stored expressions were compared. The following are
technical proposals for independent review. They are bound to document SHA-256,
procedure, page, lot, version, row ID and normalized excerpt hash in
`core/decision_engine/source_proposals.json`. The original database rows and
review statuses were left unchanged. The Akış requirement details show the
proposal and its limitations alongside the stored variants.

| Source | Finding and proposed interpretation |
|---|---|
| EUSPA OP 04/25 p.40, T5 | ISO 27001 certificate, accepted equivalent or compliance are alternatives. Equivalence and policy evidence require review. |
| EUSPA OP 04/25 p.41, T6 | Exactly two submitted references for successfully deployed software projects in a leading role within three years. The page also requires technology, architecture, letters and documentation. These are not fully represented by the count proposal. |
| EuroHPC admin p.17, F1 | Strictly above EUR 650,000 for either the two-year average or latest year. The consolidated basis and audited-account closure evidence need separate checking. |
| EuroHPC admin p.18, T1 | At least one similar project, operational in the last three years, in the relevant European supercomputing peer-review domain. Project-list evidence needs separate review. |
| Eurofound 210901/8077 p.31, B2 | Three years of data-pipeline development experience for the data engineer. The following bullets add cloud, Python, SQL, version control and English requirements. |
| EuroHPC tech p.36, SV1 | EU cloud location, at least two separate environments and quick failover. A location-only expression omits conditions. The source does not quantify “quick”. |
| EuroHPC admin p.19, P2 | At least one frontend and one backend developer, with five years of related project-management experience in EU/EFTA for the individuals proposed. Role-specific CV evidence needs review. |

Proposals cover the identified excerpt or clearly stated part of it. They
cannot establish complete eligibility. A proposed count is not proof of the
underlying evidence. Human reviewers must reconcile the stored variants and
assess the surrounding clauses and evidence before recording approval.

## Verification

- `python scripts/audit_source_mappings.py` checks PDF hashes and quote locations.
- `python scripts/check_decision_safety.py` checks the local DB read-only.
- `python -m unittest discover -s tests` covers source binding, proposed
  expressions, missing qualifiers, conflict handling and existing regressions.
- `python scripts/validate_tasks.py` and
  `python scripts/validate_eval.py --strict` check manifest and evaluation data.

The database still contains five conflicting groups and no human-verified
requirements. A proposal can be previewed, but it cannot change a verified
count. No human review was performed or recorded by the agent.

## Results

- All 9 PDF hashes matched. 19 quotes matched after normalization and one
  matched after removing punctuation/spacing differences.
- 140 unit/regression tests passed. Task validation reported 38 tasks,
  14 requirements and zero errors. Strict evaluation validation checked 30
  cases and found all 22 PDF quotes.
- A headless Chrome run on a temporary database opened the EuroHPC proposal,
  compared a hypothetical turnover scenario and showed 10 unknown criteria,
  zero newly satisfied criteria and no page errors.
- The read-only DB check still reports 20 rows, 15 groups and 5 conflicts.
  Proposals are displayed as suggestions. They have not been applied to stored
  review records or approved as complete criteria.
