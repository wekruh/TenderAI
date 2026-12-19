# V10 held-out source grading, 19 December 2026

The frozen 30-question output was independently source-graded on CPU. The
output SHA-256 is
`f150189805bd228738c8ecdda3e844cebeb896fe6fa797f97d2d63a983d4bfcd`.
The private reference-key SHA-256 is
`20b647c88f2e0ccaed8dadbe10b8b1ba4136d223d296ee23c0383e61118eefeb`.
Raw questions, answers and source documents remain outside Git.

## Method and limits

The grader checked each source PDF hash and found all 30 reference quotations on
their stated physical pages after whitespace and dash normalization. Exact
source-page hit@5 was 29/30. The miss was item 26, whose reference page 79 was
not in the retrieved five. A hit establishes page availability, not that the
answer used the relevant clause.

Complete means the answer covers the reference's material conditions with
supporting citations. Partial means some requested/reference detail is missing.
Wrong means the output answers a different clause or gives an incorrect answer.
An explicit insufficient-evidence output is counted as abstention. This is a
source-based independent grading pass, without human sign-off. A narrower
requested-scope rubric can differ from this strict reference-coverage rubric,
especially item 29, where the direct answers name the contractor but omit
agreement with EFSA and the recipients of the minutes.

## Strict counts

| Procedure | Method | Complete | Partial | Wrong | Abstain | Page hit@5 |
|---|---|---:|---:|---:|---:|---:|
| BUDG/2026/OP/0013 | C+ | 6 | 0 | 1 | 3 | 10/10 |
| BUDG/2026/OP/0013 | V10 | 1 | 0 | 0 | 9 | 10/10 |
| BUDG/2026/OP/0013 | Base direct | 2 | 1 | 0 | 7 | 10/10 |
| EC/2024/OP/0024 | C+ | 3 | 1 | 2 | 4 | 10/10 |
| EC/2024/OP/0024 | V10 | 1 | 0 | 0 | 9 | 10/10 |
| EC/2024/OP/0024 | Base direct | 2 | 1 | 0 | 7 | 10/10 |
| EFSA/2025/OP/0001 | C+ | 7 | 1 | 1 | 1 | 9/10 |
| EFSA/2025/OP/0001 | V10 | 0 | 1 | 0 | 9 | 9/10 |
| EFSA/2025/OP/0001 | Base direct | 3 | 1 | 0 | 6 | 9/10 |
| All 30 | C+ | 16 | 2 | 4 | 8 | 29/30 |
| All 30 | V10 | 2 | 1 | 0 | 27 | 29/30 |
| All 30 | Base direct | 7 | 3 | 0 | 20 | 29/30 |

C+ errors included project counts in place of duration, treatment of excess
pages in place of limits, number of tenderers in place of a deadline, and a
general change-management objective in place of standard-change attributes.
Its two partial responses omitted total framework duration or some Early Life
Support outcomes. V10's 27 abstentions were reported as lacking a valid draft.
Base direct's partial responses omitted exchange-rate nonrevision, a time limit,
or the full minutes-handling conditions.

## Decision

Do not initiate full training from this pilot. V10 produced only 2/30 strict
complete answers versus 7/30 for base direct and 16/30 for C+. The small,
procedure-disjoint test cannot establish general production quality. Retain
the frozen artifacts and investigate draft generation/verification and
source-window selection using a separate development set. The holdout has now
been inspected and must not be reused as an untouched final test.
