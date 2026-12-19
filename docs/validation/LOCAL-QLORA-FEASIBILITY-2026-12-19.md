# Local QLoRA feasibility

This is a feasibility assessment. No training, installation, download or paid
service was started for this assessment.

## Hardware

The local machine reported an RTX 4060 with 8,188 MiB VRAM, driver 617.42,
15.21 GiB physical RAM and about 89.4 GiB free on C: at inspection. The
sharded Qwen2.5-3B NF4 inference runs fit in the observed memory envelope.
Training also needs activations, gradients and optimizer state. Inference
memory therefore does not establish that a training configuration fits.

The [Transformers QLoRA guide](https://huggingface.co/docs/transformers/quantization/finetune)
describes training a small adapter over a frozen quantized base. The
[PEFT quantization guide](https://huggingface.co/docs/peft/developer_guides/quantization)
describes NF4, nested quantization and LoRA targets. The
[bitsandbytes installation guide](https://huggingface.co/docs/bitsandbytes/installation)
lists Windows CUDA support and the applicable package requirements. Check
the installed PyTorch, CUDA and bitsandbytes versions together before a pilot.
The [Qwen model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)
reports 3.09B parameters and labels the license `qwen-research`. Review the
license terms for the intended use before distributing an adapter.

A bounded pilot is plausible, with batch size 1, short token limits, gradient
checkpointing and accumulation. Measure peak allocated VRAM and system RAM
with the actual training examples. Stop on the existing resource limits.
Full training time and memory remain unmeasured for this QA task.

## Data and evaluation

`finetune/qa_data.py` generates 840 synthetic training, 84 validation and 84
test examples by default using disjoint synthetic procedure IDs. These are
template-generated examples. Their shared families limit what the test can
show about new tender procedures. Existing extraction datasets and historical
V9 pilots target a different output task. The
[resumed V9 pilot](V9-RESUMED-PILOT-2026-12-19.md) did not improve the real
extraction gate and does not establish QA gains.

For a QA pilot, first build reviewed question/evidence/answer records with
document hash, physical page, procedure, conditions and explicit insufficient
examples. Split by procedure before authoring or training. Keep all inspected
evaluation sets out of training and reserve genuinely new procedures for a
final test. The [TRL dataset guide](https://huggingface.co/docs/trl/en/dataset_formats)
documents conversational and prompt-completion formats. The
[SFT guide](https://huggingface.co/docs/trl/en/sft_trainer) describes masking
loss to completion or assistant tokens. Verify masking against the selected
chat template and check citations, wrong answers and abstentions alongside
complete answers on the held-out procedures.
