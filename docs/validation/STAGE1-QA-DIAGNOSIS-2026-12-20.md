# Stage 1 QA diagnosis — 2026-12-20

## Scope and method

30 previously inspected V10 holdout questions, used as development data only.
A is the cached historical C+ output. B supplies the reference page directly.
C supplies a verified reference excerpt directly. B and C use the same C+
generator and base model. References were checked against local PDF hashes
and normalized text, without human approval. References contain answer-bearing
text by design and are diagnostic interventions, not deployable retrieval.
The 30 questions cover three source PDFs and are not an independent blind test.

## Provisional semantic grading

| Condition | Full | Partial | Wrong | No answer |
|---|---:|---:|---:|---:|
| A cached C+ | 16 | 2 | 4 | 8 |
| B reference page | 16 | 2 | 5 | 7 |
| C reference excerpt | 17 | 2 | 0 | 11 |

Agent-assigned grades are provisional and require human review. A uses cached
outputs, so differences may include historical configuration effects.
A/B/C totals each equal 30. Sample review covered IDs 07, 11, 12, 25 and 29.
For 07 and 25 the excerpt answers the core question while omitting relevant
qualifiers or rationale. 11, 12 and 29 match the checked reference.

## Interpretation

Providing the correct page alone did not improve full-answer count. Providing
the reference excerpt removed observed wrong answers in this sample and
increased abstentions. This does not establish that a new model or training
would improve performance. The offline loss audit reproduced 11 C abstentions
with no eligible source windows. The lexical matching thresholds in
`core/generation/experimental_fallback.py` can reject relevant excerpts
with low token overlap. Reference selection, semantic grading and generation
behavior remain confounded. Inspect false rejections on separate development
data before changing thresholds. Preserve grounding and abstention safeguards.

## Safety and reproducibility

The monitored local run completed 30/30. Telemetry recorded 58°C maximum GPU
temperature, 76.5% maximum RAM, 3634 MiB maximum VRAM and at least
100057292800 bytes free on the monitored drive. Private outputs and references
remain under the local application data directory. No weights or source text
are included in this report. Use `scripts/stage1_diagnosis.py` with its
monitored launch mode and `scripts/stage1_loss_audit.py` for the offline audit.
The launch requires fresh output paths and local model artifacts.
The GitHub EVAL-004 and VAL-FINAL issues were open and unassigned when checked.
This diagnostic does not close either issue or satisfy final human review.

## Recorded commands

Using the local TenderAI-v5 virtual environment, the agent ran

- `scripts/stage1_diagnosis.py launch --work <local-stage1> --base <local-sharded-model>` — exit 0, 30/30.
- `-m unittest discover -s tests -p test_stage1_diagnosis.py -v` — 5 passed.
- `scripts/stage1_loss_audit.py` — exit 0.
- `scripts/monitor_gpu_job.py --duration-minutes 1 --log <new-log> --disk <local-stage1> -- <python> -c "print('owned process monitor test')"` — exit 0.

The offline audit writes a new output file and requires its destination to be
absent. Results are based on a single model run and provisional grades.
The detailed audit found 12 candidates rejected by coverage in seven questions.
The remaining four C abstentions lost candidates at earlier filters. These
counts identify software filtering behavior and do not establish semantic
correctness of the rejected candidates.
