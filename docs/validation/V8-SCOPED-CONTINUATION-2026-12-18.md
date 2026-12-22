# V8 scoped continuation experiment

## Decision

Keep V5 as the baseline. V8 did not improve the frozen F development comparison.
No application default or model was promoted. This small experiment cannot establish
generalization or legal eligibility.

## Data and objective

The independently screened local gate contained 6 source rows and 7 positive
targets. One row contained multiple conditions for the same certification field
and was excluded by the scoped objective. The resulting 5 rows contain four
current-ratio thresholds and one trade-register condition. All five originated
in the earlier 24-row batch. The 131-row batch contributed no training examples
after source, partition, and near-duplicate screening. No candidate was converted
to a human-verified full label.

The real task requests one named field and supervises its explicitly supported
condition. Other conditions are outside that prompt and receive no negative
labels. This is a separate scoped extraction task, not a complete extraction
label. Synthetic replay uses the original full extraction task at four examples
per real condition. The fixed pilot used 2 real and 8 replay examples. The full
run started again from V5 with 5 real and 20 replay examples. Both used one epoch,
learning rate 0.00001, seed 42, batch size 1, accumulation 1 and no warmup.
Validation loss used 46 synthetic validation examples and was not used as a real
holdout score. Source attribution, OGL exclusions and the independent screening
rationale remain in the local gate and source records. Rights clearance is limited
to this screened experiment and does not establish third-party rights generally.

## Execution

The first pilot was stopped by the fail-closed monitor at 94.3% RAM during the
original checkpoint load. A lossless local re-shard compared all 434 tensors
exactly and preserved the original pinned snapshot. The next pilot completed
without a weight change because its one effective step had zero warmup learning
rate. Accumulation and warmup were corrected before the successful pilot.

Successful pilot performed 10 steps with L2 adapter delta 0.10910. Full run
performed 25 steps with L2 delta 0.23563, train loss 0.20079 and synthetic validation
loss 0.001713. The monitor stopped jobs at GPU temperature ≥85°C, RAM >90%, disk
free ≤30 GiB, missing telemetry or the deadline. Successful full-run sampled peaks
were 65°C, 76.2% RAM and 7014 MiB device memory, with 107.3 GiB minimum free disk.
PyTorch peak allocated memory was 4,938,382,336 bytes. Samples were taken every
five seconds and may miss short peaks.

## Frozen F comparison

| Metric | V5 real 22 | V8 real 22 | V5 synthetic 46 | V8 synthetic 46 |
| --- | ---: | ---: | ---: | ---: |
| Schema valid | 1.0000 | 1.0000 | 1.0000 | 1.0000 |
| Exact | 0.3182 | 0.3182 | 0.8696 | 0.8696 |
| Core precision | 0.6667 | 0.6522 | 1.0000 | 1.0000 |
| Core recall | 0.7619 | 0.7143 | 0.9062 | 0.9062 |
| Core F1 | 0.7111 | 0.6818 | 0.9508 | 0.9508 |
| Full atom F1 | 0.4444 | 0.4091 | 0.8525 | 0.8525 |

Real exact matches stayed at 7/22 with no gains or losses. Six raw real outputs
changed, but only `hpc_sv1` changed its score. It lost one matched core atom.
Synthetic raw outputs were identical. The comparison checks reference identity,
input hash, model revision and F prompt settings. The V8 base used the exact
lossless re-shard of the pinned V5 weights. Both used NF4 double quantization,
FP16 compute and greedy decoding. These are previously inspected development
sets, not an independent final evaluation.

## Evidence and checks

Local evidence lives under `%LOCALAPPDATA%/TenderAI-v8/` in `pilot-r2`, `full`,
`eval-real`, `eval-synth`, `paired-real.json`, `paired-synth.json` and corresponding
monitor logs. Source and rights evidence lives under `%LOCALAPPDATA%/TenderAI-v7-data/`
in the V8 gate and its audit. Model artifacts and source text are kept local.

`PYTHONUTF8=1 python -m unittest discover -s tests -v` passed 356 tests with 6 skipped.
`python scripts/validate_tasks.py` reported 38 tasks, 14 requirements and 0 errors.
The initial Windows locale run had two decoding errors, resolved by enabling UTF-8.
No training data, models or private review records were committed.
