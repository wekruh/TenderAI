# Stage 12 document-first pilot

## Scope

An isolated SQLite knowledge index stores candidate clauses, nearby text, typed date, money, duration and eligibility markers, and table rows with physical page, document hash and scope metadata. The answer path uses the local model, table solver and source binding, with the original C+ result as fallback. Existing application defaults remain unchanged.

Extracted facts are unreviewed candidates. Clause boundaries, lexical retrieval, table alignment and lexical source screening are heuristic. They cannot establish full eligibility or semantic entailment.

## Evaluation status

Preparation and retrieval only. Full answer generation was not run because the required 6 GiB available RAM headroom was not sustained. No answer accuracy, target attainment or end-to-end superiority is claimed. The monitored preparation outputs and private source documents remain outside Git.

## Reproduction

```powershell
python -m unittest discover -s tests -p "test_stage12*.py"
python scripts/validate_tasks.py
python scripts/stage12_run.py preflight --work <private-work-dir> --base <local-sharded-model>
python scripts/stage12_run.py launch-prepare --work <fresh-private-work-dir> --base <local-sharded-model>
```

Use the existing local venv and model. The launcher requires monitored execution. Use a fresh working directory for each run. Full launch is intended for a later run with sufficient headroom. Monitor physical RAM, commit charge, free disk and GPU temperature throughout. Never terminate unrelated processes.

## Limitations and next decision

Historical and fresh documents are pilot samples. Procedures must be separated and references independently reviewed before final evaluation. Retrieval page hits do not establish answer correctness. Complete the monitored inference comparison against C+ when memory headroom permits, then evaluate source support and abstention on held-out procedures.

## Retrieval results

Past pilot, 15 scored reference pages. Knowledge-base Hit@1/3/5 was 4/15, 11/15, 14/15. Existing retrieval was 4/15, 11/15, 13/15.

Fresh pilot, 15 answerable reference pages. Two Cambridge questions were excluded as repeats and one unanswerable question was excluded from the page-hit denominator. Knowledge-base Hit@1/3/5 was 12/15, 14/15, 14/15. Existing retrieval was 13/15, 15/15, 15/15. These counts require the exact reference document and page. They measure page retrieval only. Reference labels remain provisional.

The knowledge-base path missed the reference page in S12-15 at five results. This pilot does not establish that the new architecture improves end-to-end answers. Existing retrieval is stronger on the fresh page metric.

## Test results

Eight Stage 12 unit tests passed. Task validation reported 38 tasks, 14 requirements and zero errors. No model inference was completed. The execution guard required 6 GiB available RAM before inference and did not sustain the required headroom within its ten-minute window.
