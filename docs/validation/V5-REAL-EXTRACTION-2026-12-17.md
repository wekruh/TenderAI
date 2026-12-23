# V5 real extraction evaluation

The V5 evaluator compares the Qwen2.5-3B-Instruct base with its own
adapter on the same 22 reviewed real development excerpts used for V3
and V4. V3 and V4 use Qwen2.5-1.5B-Instruct and must be compared through
their saved predictions. A difference between versions includes the change
in base model size and cannot be attributed solely to fine-tuning.

The base revision is `aa8e72537993ba99e69dfaafa59ed015b17504d1`.
The evaluator loads local files only, records adapter and data hashes,
uses greedy decoding with 320 new tokens, and writes raw predictions
with procedure, document and page provenance. Use MPS float16 for the
closest comparison to the archived V3 and V4 settings. CPU uses float32
and CUDA uses float16. An optional `--limit` is for plumbing only.

After obtaining the trained adapter and pinned local snapshot, run

```sh
python scripts/evaluate_real_extraction_v5.py --model-path SNAPSHOT \
  --adapter ADAPTER --device mps --out NEW_OUTPUT
python scripts/compare_real_extraction.py \
  --baseline outputs/v3-real-eval-a66b56aa4b/predictions.jsonl \
  --candidate NEW_OUTPUT/predictions.jsonl --candidate-label v5 --out V3_V5.json
python scripts/compare_real_extraction.py \
  --baseline outputs/v4-real-eval-556b6cddf7/predictions.jsonl --baseline-label v4 \
  --candidate NEW_OUTPUT/predictions.jsonl --candidate-label v5 --out V4_V5.json
```

The 22 examples have been inspected during development. They do not
constitute an independent held-out test. Review status and source
references are preserved as recorded. The comparison checks reference
identity and provenance and recomputes scores from raw output. Inspect
per-case errors and the same-base comparison before interpreting changes.
Synthetic training and evaluation must be reported separately. Unknown
procedure metadata prevents establishing complete procedure independence
for inherited synthetic rows. Human review and independent validation
remain pending.

## Source checks

`python scripts/validate_eval.py --strict` passed with 30 reviewed cases
and 22 evidence quotes found. A separate
`python scripts/check_real_extraction_sources.py` run checked the seven
pinned PDF hashes and found 19 of the 22 extraction excerpts by strict
normalized substring matching on their recorded pages. The unmatched
IDs were `eacea_senior`, `ec_lang_b2` and `ec_lang_c1`. PDF extraction
shows a space inside the quoted word “Senior” and Unicode hyphens in
the two language levels. These formatting differences require inspection
before treating the source check as passed. No labels were changed.

## Observed baseline and training status

The local MPS float16 base-only run completed on 22 development excerpts.
JSON validity was 0.9091, schema validity 0.2727, exact match 0.0000 and
core F1 0.3000. The data SHA-256 was
`ba259d5bd26d2b66ce013287c2e8783879a61d3b7689f3cb11983b804b869ca3`.
Raw predictions and settings remain in the ignored local
`outputs/v5-base-real-eval-20261217/` directory. No V5 adapter was trained
or evaluated. Colab rejected the free T4 allocation twice because of usage
limits. No paid resources were purchased.

## Windows CUDA run

Use Python 3.11 in a fresh virtual environment. Python 3.11 was used for
the local project checks; Windows CUDA execution remains unverified.
The V5 trainer requires at least 10 GiB of GPU memory. Check
`nvidia-smi` first. An 8 GiB device cannot pass this guard. The model
snapshot is about 6.2 GB, and training checkpoints require additional
disk space. Qwen2.5-3B-Instruct uses the
[Qwen Research License](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct/blob/aa8e72537993ba99e69dfaafa59ed015b17504d1/LICENSE)
for noncommercial research. Check the license before use.

Clone the repository and select the branch containing this change. In
PowerShell, from the repository root, create the environment.

```powershell
py -3.11 -m venv .venv-v5
.\.venv-v5\Scripts\Activate.ps1
python -m pip install --upgrade pip
nvidia-smi
```

Install a CUDA-enabled PyTorch build using the
[official selector](https://pytorch.org/get-started/locally/) for the
installed driver. Then install the pinned application dependencies and
check CUDA. The [bitsandbytes installation guide](https://huggingface.co/docs/bitsandbytes/installation)
lists supported Windows CUDA builds.

```powershell
python -m pip install "transformers==4.57.6" "peft==0.18.1" "accelerate==1.12.0" "bitsandbytes==0.49.1" "huggingface-hub==0.36.0"
python -c "import torch; print(torch.__version__, torch.cuda.is_available()); print(torch.cuda.get_device_properties(0) if torch.cuda.is_available() else 'CUDA unavailable')"
$Snapshot = python -c "from huggingface_hub import snapshot_download; print(snapshot_download('Qwen/Qwen2.5-3B-Instruct', revision='aa8e72537993ba99e69dfaafa59ed015b17504d1', allow_patterns=['*.json','*.safetensors','*.txt','*.model','LICENSE']))"
```

The tracked synthetic V4 splits contain 2,010 training, 46 validation and
46 synthetic test rows. The trainer verifies their hashes and the
pinned snapshot. Use new output directories. Run each stage only after
the preceding stage succeeds.

```powershell
python -m finetune.train_v5 --model-path "$Snapshot" --data data/finetune/v4 --output outputs/v5/smoke --stage smoke
python -m finetune.train_v5 --model-path "$Snapshot" --data data/finetune/v4 --output outputs/v5/pilot --stage pilot --smoke-output outputs/v5/smoke
python -m finetune.train_v5 --model-path "$Snapshot" --data data/finetune/v4 --output outputs/v5/full --stage full --smoke-output outputs/v5/smoke --pilot-output outputs/v5/pilot
python -m finetune.colab_evaluate_v4 --model "$Snapshot" --adapter outputs/v5/full/adapter --data data/finetune/v4 --split test_synthetic --out outputs/v5/synthetic_evaluation
python scripts/evaluate_real_extraction_v5.py --model-path "$Snapshot" --adapter outputs/v5/full/adapter --device cuda --out outputs/v5/real_development
```

The real evaluation uses the tracked reviewed development excerpts.
Source PDFs, local models, generated outputs and environments are
ignored by Git. To check source pages, obtain the official PDFs via
`python scripts/bootstrap.py` after installing project requirements.
Archived V3/V4 prediction files under `outputs/` are also absent after
a clone and must be restored from a trusted local copy for comparisons.
The source audit currently reports three formatting mismatches.

The optional bounded Apple Silicon pilot in
`scripts/train_mlx_v5_pilot.py` has only key-mapping unit tests.
Its training and PEFT export have not been verified on hardware.

## Local checks

On Python 3.11.15, `python -m unittest discover -s tests -v` passed
265 tests. `python scripts/validate_tasks.py` reported 38 tasks,
14 requirements and zero errors. `python scripts/validate_eval.py --strict`
reported 30 reviewed cases and 22 matching evidence quotes.
`python scripts/build_colab_extraction_v5.py --verify outputs/tenderai-v5-colab.zip`
verified the allowlisted synthetic archive. These checks do not validate
CUDA training or establish independent model quality.
