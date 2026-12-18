# V5 grounding variants

Freeze these variants before scoring on the reused 22 real development cases.
All use V5 F, the same model, NF4, greedy decoding and token budgets.

- numeric adds explicit threshold, units and logical relationship checks to extraction instructions.
- coverage extends identification with clause-by-clause scanning.
- review adds a final self-check instruction within extraction. It does not add a separate model call.

Compare each variant with saved F outputs using unchanged metrics.
The development set is exploratory and has been inspected before.
Only the best candidate is evaluated on the 46 historical synthetic cases.
No real test labels are supplied to the model. No training is performed.

## Results

| Variant | Core F1 | Precision | Recall | Exact | Schema | Field F1 |
|---|---:|---:|---:|---:|---:|---:|
| F baseline | 71.11% | 66.67% | 76.19% | 31.82% | 100% | 80% |
| Numeric and logic instruction | 65.12% | 63.64% | 66.67% | 31.82% | 100% | 74.42% |
| Coverage instruction | 69.77% | 68.18% | 71.43% | 36.36% | 100% | 79.07% |
| Final self-check instruction | 66.67% | 62.50% | 71.43% | 27.27% | 100% | 75.56% |

Mean seconds per case were 4.278, 4.773 and 4.842 for numeric,
coverage and review respectively. Coverage gained exact match on
budg_ai without losing an exact match. Numeric gained budg_ai and lost
eurofound_b2. Review lost budg_ffc. All three passed schema validation
on 22/22 cases. The coverage variant on 46 historical synthetic cases
scored 95.08% core F1, 84.78% exact and 100% schema validity.

## Decision and limitations

Retain the original F method for core F1. Coverage slightly improved
precision and exact match while reducing recall. This is exploratory
evidence on reused development cases. No new independent test was run.
The review variant adds a self-check instruction to the existing extraction
call and does not perform a separate model pass.

The initial launch failed before model loading because the wrapper lacked
the repository import path. The path was corrected and all three variants
completed with the same frozen prompts. The local monitor stopped no jobs.
Raw evidence remains in %LOCALAPPDATA%/TenderAI-v5 under ground-numeric,
ground-coverage, ground-review and ground-coverage-synth. The associated
monitor logs are also local. Run the wrapper with --variant numeric,
coverage or review and the pinned model and V5 adapter paths.
Three CPU configuration tests passed.
