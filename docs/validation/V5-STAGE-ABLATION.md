# V5 stage ablation

Freeze two variants before scoring on the 22 reused real development cases.

- no_spans retains the full excerpt and omits the identified span list from extraction.
- spans_only supplies only verified identified spans as the excerpt. Empty lists produce an empty excerpt.

Both retain the same identification call, pinned V5 adapter, NF4,
constrained extraction, greedy decoding and token limits as F. These
counterfactuals measure the effect of available evidence at extraction.
They cannot prove whether a reference is correct or isolate all errors.
The same scorer is used without changing references or thresholds.
No training or prompt tuning is planned.

## Results

| Extraction evidence | Core F1 | Precision | Recall | Exact | Schema |
|---|---:|---:|---:|---:|---:|
| F full excerpt and spans | 71.11% | 66.67% | 76.19% | 31.82% | 100% |
| Full excerpt without spans | 59.09% | 56.52% | 61.90% | 27.27% | 100% |
| Spans only | 46.15% | 50.00% | 42.86% | 22.73% | 100% |

Identification raw outputs matched the saved F baseline on all 22 cases
for both runs. The full excerpt without spans lost core matches on
hpc_p2, hpc_sv1 and ec_patch, while gaining one on hpc_p3.
Spans only lost matches on hpc_t1, eurofound_b2, hpc_p1, hpc_p2,
hpc_p3 and ec_patch. Restricting the input can discard useful context
even when an extracted span is verbatim. Empty span lists also remove
the entire excerpt in the spans-only variant.

The full excerpt plus candidate spans remains preferred. These
counterfactuals show dependence on evidence presentation, and cannot
assign every mistake to a single stage. Schema validity does not
establish semantic correctness. References are reused development
labels and may contain the previously documented discrepancies.

Both monitored jobs exited successfully. Predictions and paired
case summaries are local under %LOCALAPPDATA%/TenderAI-v5 in
ablate-no_spans, ablate-spans_only and their paired JSON files.
Run scripts/summarize_v5_stage_ablation.py with --baseline,
--candidate and --out to reproduce paired counts.

| Case | F matched / predicted / reference | No spans matched change | Spans only matched change |
|---|---:|---:|---:|
| euspa_t5 | 1 / 2 / 2 | +0 | +0 |
| euspa_t6 | 0 / 1 / 1 | +0 | +0 |
| hpc_t1 | 1 / 1 / 1 | +0 | -1 |
| eurofound_b2 | 1 / 1 / 1 | +0 | -1 |
| ec_f1 | 1 / 1 / 1 | +0 | +0 |
| hpc_p1 | 1 / 1 / 1 | +0 | -1 |
| hpc_p2 | 2 / 2 / 3 | -2 | -2 |
| hpc_p3 | 1 / 1 / 2 | +1 | -1 |
| hpc_team | 1 / 1 / 1 | +0 | +0 |
| hpc_eu_team | 0 / 2 / 0 | +0 | +0 |
| hpc_sv1 | 1 / 4 / 1 | -1 | +0 |
| hpc_sv6 | 1 / 1 / 1 | +0 | +0 |
| eacea_senior | 1 / 1 / 1 | +0 | +0 |
| eacea_training | 0 / 0 / 0 | +0 | +0 |
| ec_parf | 0 / 0 / 1 | +0 | +0 |
| ec_guarantee | 1 / 1 / 1 | +0 | +0 |
| ec_patch | 1 / 2 / 1 | -1 | -1 |
| ec_lang_b2 | 1 / 1 / 1 | +0 | +0 |
| ec_lang_c1 | 1 / 1 / 1 | +0 | +0 |
| budg_ffc | 0 / 0 / 0 | +0 | +0 |
| budg_ai | 0 / 0 / 0 | +0 | +0 |
| hpc_min_req | 0 / 0 / 0 | +0 | +0 |

## Larger model feasibility

The official cards list [Qwen3-4B](https://huggingface.co/Qwen/Qwen3-4B)
at 4.0B parameters, [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B)
at 8.2B, and [Qwen2.5-7B-Instruct](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct)
at 7.61B. All three cards list Apache 2.0. Ideal four-bit weight
storage alone is approximately 2.0, 4.1 and 3.8 decimal GB respectively.
This arithmetic excludes quantization metadata, unquantized layers,
activations, adapters, optimizer state and CUDA overhead.

The [PEFT quantization guide](https://huggingface.co/docs/peft/developer_guides/quantization)
describes NF4 and LoRA preparation. The existing 3B training run peaked
at 5.06 GB of PyTorch allocated GPU memory and 7,853 MiB sampled device
usage. A 4B pilot is the lower-risk next training experiment. No fit
has been demonstrated for 4B or 8B training on this machine.
A 7B or 8B inference fit does not establish training fit.

Gate any V7 training on a documented data plan, independent procedure
holdout, baseline comparison and a short monitored pilot with the
existing safety limits. Evaluate a 4B candidate against V5 F before
committing to a full run. The present results favor retaining V5 F.
No new training, model download or integration was performed here.
