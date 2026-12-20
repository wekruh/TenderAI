# Stage 8 document layout and table pilot

The isolated layout experiment preserves table rows, headings and source metadata where detected. It uses the Stage 7 PDFs and the same 18 questions, plus five table questions fixed before the run. The extra questions use the Telscombe Civic Centre and Twitten 1 schedules. These are development questions, not a blind test.

## Provisional results

| Set | Fully correct | Partial | Wrong | Abstained |
|---|---:|---:|---:|---:|
| Stage 7, original 18 | 7 | 1 | 1 | 9 |
| Stage 8, original 18 | 5 | 2 | 5 | 6 |
| Stage 8, extra 5 | 0 | 1 | 2 | 2 |

Manual source and answer assessment is provisional and lacks human review. The original 18 comparison uses the earlier Stage 7 grades. Abstentions include genuinely unanswerable questions and missed answerable ones. The additional five have no Stage 7 paired run.

The Civic Centre grass-edge row lists quantity 7 and monthly frequency with at least 14 days between cuts. Cost fields are blank. S7-18 still treated 7 as a price. S8-02 produced an unsupported £14 and S8-04 used a different row and an unsupported price. S8-03 identified the litter-pick frequency but omitted quantity 6. The layout output is therefore insufficient to establish correct table interpretation. Keep application defaults unchanged.

## Reproduction and limits

The runner uses the local model and isolated Stage 7 source PDFs. Private questions, outputs and reference keys remain outside Git in the local Stage 8 directory. See scripts/stage8_run.py for launch arguments and tests/test_stage8_run.py for input checks. Layout detection can mistake aligned prose for tables and may omit multiline cells. Stage 7 documents are all in one sector and have been inspected during development. No independent generalization or human approval is established.

## Price-support diagnostic

A subsequent CPU replay added an explicit price/currency support check to the
same generated answers. Accepted outputs fell from 15 to 10. It rejected the
unsupported price interpretations in S7-18, S8-02 and S8-04. It also rejected
S7-04 and S7-10 on a price-without-currency rule, which may falsely treat dates
or years as prices. The check is experimental and requires refinement.
It has not been evaluated on independent documents.

The corrected price diagnostic supersedes the initial replay above. It keeps
dates and years from triggering the price rule in S7-04 and S7-10. Acceptance
is 12/15 previously accepted outputs. It rejects S7-18, S8-02 and S8-04 for
missing price/currency support. This is a retrospective diagnostic on observed
errors, and does not demonstrate generalization or detect all incorrect rows.

Checks passed with the local virtual environment using unittest discovery for
test_stage8*.py (8 tests) and test_stage7*.py (6 tests) before the final price
revision. Task manifest validation reported zero errors.
