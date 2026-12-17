# V5 F–H inference experiments

## Frozen design

Use the same frozen V5 adapter, pinned 3B base, NF4 double quantization,
greedy decoding and 22 inspected real development excerpts as A–E.
The original scoring and strict diagnostics remain unchanged. No training
or prompt selection is performed.

| Method | Identification | Extraction |
|---|---|---|
| F | E verbatim-span identification, 160 tokens | E prompt with C schema constraint, 320 tokens |
| G | E verbatim-span identification, 160 tokens | E prompt with B grounding instruction, 320 tokens |
| H | E verbatim-span identification, 160 tokens | E prompt with B grounding instruction and C schema constraint, 320 tokens |

Keep the original excerpt and only verbatim verified spans in extraction.
An invalid identification response supplies no spans. The exact instructions
and grammar are those recorded in [A–E](V5-INFERENCE-EXPERIMENTS.md) and
`finetune/constrained_v5.py`. Compare every method against A and E.
Record per-case raw outputs, strict JSON, schema errors, span verification,
token counts, synchronized latency and CUDA peak memory. Keep raw outputs
outside Git. The development set has been inspected repeatedly and cannot
establish independent generalization.

## Results

All three GPU runs completed on all 22 excerpts. Identification raw
outputs matched E for 22/22 cases in each method. Each had verified
spans for 15/22. Percentages use the unchanged original scorer.

| Metric | A | E | F | G | H |
|---|---:|---:|---:|---:|---:|
| Core F1 | 59.09 | 69.77 | 71.11 | 53.33 | 59.09 |
| Core precision | 56.52 | 68.18 | 66.67 | 50 | 56.52 |
| Core recall | 61.90 | 71.43 | 76.19 | 57.14 | 61.90 |
| Exact match | 27.27 | 31.82 | 31.82 | 31.82 | 31.82 |
| Schema validity | 77.27 | 81.82 | 100 | 81.82 | 100 |
| Field F1 | 72.73 | 79.07 | 80 | 71.11 | 77.27 |
| Mandatory accuracy | 86.36 | 86.36 | 86.36 | 90.91 | 90.91 |
| Logic shape accuracy | 63.64 | 72.73 | 72.73 | 72.73 | 72.73 |
| Strict JSON objects | 21/22 | 22/22 | 22/22 | 21/22 | 22/22 |
| Mean seconds | 3.399 | 4.559 | 4.641 | 5.118 | 5.670 |

F had 16 correct core conditions out of 24 predicted and 21 reference.
G had 12/24/21 and H had 13/23/21. Peak CUDA allocated bytes were
2,294,606,848 for F and 2,304,800,256 for G and H. All reserved
3,703,570,432 bytes. Timings include identification and extraction.

## Paired outcomes

F gained no exact matches or losses against E. It gained schema validity
for `hpc_p1`, `hpc_p3`, `hpc_sv1` and `ec_patch` without losses.
Against A it gained exact matches on `ec_guarantee` and `budg_ffc` and
lost `budg_ai`. Its core-count improvement over E came from `hpc_sv1`,
which moved from 0/2 correct/predicted to 1/4. Extra unmatched
conditions remain a concern.

G gained exact match on `budg_ai` and lost `eurofound_b2` against E.
Schema validity was unchanged by case. Against A it gained exact match
on `ec_guarantee` and `budg_ffc`, lost `eurofound_b2`, gained schema
validity on `eacea_training` and `budg_ffc`, and lost `ec_patch`.
G and H lost core matches on `hpc_p2` and `hpc_p3` relative to E.
H had the same exact-match transitions as G against A and E, and
gained the same four schema-valid cases as F against E.
H gained five schema-valid cases against A without losses.
Logic-shape transitions are recorded in the local summary.

## Decision

F met the initial Core F1, recall, schema and field targets on this
development set. Precision and exact match remained below target.
F is a candidate for independent evaluation. The inspected examples
cannot establish generalization, and a valid schema does not verify
source support. No application integration or V6 training was performed.

## Evidence and reproduction

Use `scripts/run_v5_inference_experiment.py` with `--method F`, `G` or
`H`, the same pinned snapshot and adapter, and a new output directory.
Run `python scripts/summarize_v5_fgh.py --root ROOT --out NEW_JSON`
with the A/E and F/G/H directories under ROOT. The first summary attempt
failed on a Python import path, which was corrected before the successful
summary. No GPU run was repeated for this correction.

Local evidence is under `%LOCALAPPDATA%/TenderAI-v5` in
`phase3-F`, `phase3-G`, `phase3-H`, `phase3-summary.json` and
`phase3-regression.log`. Raw outputs remain outside Git. The full
regression suite ran 277 tests, 271 passed and 6 skipped.
