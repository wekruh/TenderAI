# Stage 10 — Hybrid QA pilot

## Scope

Experimental routing combines the Stage 9 table solver and Stage 7 source binding for textual model outputs. The existing application defaults are unchanged. The baseline runs C+ separately using the same retrieval hits and local model. Hybrid text generation uses a different prompt and can abstain, so comparisons reflect the full paths.

## Results

Provisional manual content grades, in full / partial / wrong / abstained order:

| Set | C+ | Hybrid |
|---|---|---|
| Previous 23 | 13 / 2 / 1 / 7 | 9 / 1 / 1 / 12 |
| Fresh 15 | 6 / 1 / 1 / 7 | 4 / 0 / 2 / 9 |

These are content grades, pending human review and separate source-support checks. The hybrid missed answers and still produced unsupported numeric claims on the fresh set. Do not promote it to the default. The previous set was used in development. Fresh procedures were selected before the run with separate references, but exhaustive historical overlap checks were not performed.

## Fresh sources

- [Wem](https://www.wem.gov.uk/sites/default/files/uploads/invitation_to_tender_0.pdf)
- [Credenhill](https://credenhill-pc.gov.uk/wp-content/uploads/2025/01/2025-2028-Credenhill-Parish-Council-Tender-Parish-Maintenance.pdf)
- [Shropshire](https://next.shropshire.gov.uk/media/j2flvm13/rmcb052-asbestos-consultacu-surveying-and-monitoring-works-disclosed.pdf)

PDF hashes, questions, references, outputs and monitor logs are stored locally in the private Stage 10 workspace outside Git.

## Safety and execution

Separate monitored runs completed for the previous and fresh sets. Peak RAM was 61.9% and 62.6%, minimum available RAM 5.80 and 5.70 GiB, GPU peaks 65 and 64°C, and free disk remained at least 91.4 GiB. Commit peaks were 54.6% and 56.42%. Earlier Windows crash cause remains unconfirmed. Monitoring now checks available RAM and commit charge in addition to GPU, RAM and disk, with a fail-closed worker monitor.

Relevant tests: python -m unittest discover -s tests -p "test_stage10*.py". Record actual test results with the final audit.
The Stage 10 test command passed 9 tests. python scripts/validate_tasks.py reported 38 tasks, 14 requirements and 0 errors. Fresh novelty checks covered document names against Stage 7, with incomplete archive coverage. No GPU was used for the test suite.

The fresh baseline was corrected after checking the cited Shropshire page 24 for S10-14. S10-13 reference interpretation remains uncertain.
S10-13 has conflicting wording between the notice and ITT variant-bid clause. Treat its binary reference as uncertain. Hybrid table route answered 3 and abstained on 3 of the previous 23; no fresh question used the table route. Fresh hybrid outcomes used text routing only.
