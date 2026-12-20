# Stage 12 document-first pilot

## Scope

An isolated SQLite knowledge index stores candidate clauses, nearby text, typed date, money, duration and eligibility markers, and table rows with physical page, document hash and scope metadata. The answer path uses the local model, table solver and source binding, with the original C+ result as fallback. Existing application defaults remain unchanged.

Extracted facts are unreviewed candidates. Clause boundaries, lexical retrieval, table alignment and lexical source screening are heuristic. They cannot establish full eligibility or semantic entailment.

## Evaluation status

Preparation and retrieval completed. The initial inference attempt stopped when the 6 GiB startup headroom was unavailable. The resumed inference results are recorded below. Private source documents remain outside Git.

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

The knowledge-base path missed the reference page in S12-15 at five results. Existing retrieval is stronger on the fresh page metric.

## Provisional answer scoring

The following are full / partial / wrong / abstained counts. S10-13 was excluded from past scoring because the source is ambiguous. The two repeated Cambridge questions were excluded from fresh scoring. The fresh set includes one unanswerable question.

| Set | C+ | Stage 12 |
| --- | --- | --- |
| Past, 14 | 6 / 0 / 1 / 7 | 6 / 1 / 3 / 4 |
| Fresh, 16 | 6 / 1 / 1 / 8 | 10 / 0 / 2 / 4 |

Manual provisional source checks found explicit support for the six full C+ answers and ten full Stage 12 answers on the fresh set. Both correctly abstained on S12-06. On the past set, six full answers per method had explicit cited support. These are agent assessments awaiting human review. The small, sector-skewed pilot does not establish generalization or the 75% target. Stage 12 made more wrong answers on both sets. Keep the existing application defaults pending independent evaluation.

## Resumed inference

The pilot resumed with a 5 GiB startup guard. A one-question smoke test passed, followed by sequential past and fresh runs using the saved prepared records. Both exited successfully. Logs and source documents remain in the private `TenderAI-stage12` directory under LOCALAPPDATA.

| Run | Questions | Maximum RAM | Minimum available | Maximum GPU temperature | Maximum commit |
| --- | ---: | ---: | ---: | ---: | ---: |
| smoke-resume | 1 | 68.5% | 4.79 GiB | 48°C | 61.97% |
| past-resume | 15 | 66.6% | 5.08 GiB | 63°C | 60.78% |
| fresh-resume | 18 | 66.2% | 5.15 GiB | 65°C | 60.47% |

No stop was triggered. Monitoring samples physical RAM, commit, GPU temperature and disk at one-second intervals and stops only the owned Windows job on failure. The startup check requires 5 GiB available. Runtime stops at 3 GiB available or below, RAM or commit at 80%, GPU at 80°C, disk below 35 GiB, or monitor failure.

The past run used KB responses on 10 questions and C+ fallback on 5. The fresh run used KB on 10 and C+ fallback on 8. Neither run selected a table answer. These routes do not establish semantic support.

Resume commands use separate private directories containing the saved prepared.jsonl and the existing local sharded base.

```powershell
python scripts/stage12_run.py launch-infer --work <private-resume-dir> --base <local-sharded-model>
python -m unittest discover -s tests -p "test_stage12_startup.py"
```

## Test results

Eight Stage 12 unit tests and the startup boundary test passed. Task validation previously reported 38 tasks, 14 requirements and zero errors.
