# V4 extraction training

The V4 package contains synthetic data only, the training code and an unexecuted
Colab notebook. It does not contain model weights or real excerpts. V3 is
preserved. The pinned base is Qwen/Qwen2.5-1.5B-Instruct at
`989aa7980e4cf806f80c7fef2b1adb7bc71aa306`.

## Build and verify

Run from the repository root.

```sh
python3 scripts/build_colab_extraction_v4.py --output /tmp/tenderai-v4-colab.zip
python3 scripts/build_colab_extraction_v4.py --verify /tmp/tenderai-v4-colab.zip
shasum -a 256 /tmp/tenderai-v4-colab.zip
```

The builder refuses to overwrite an existing archive. It checks an allowlist,
synthetic provenance, schema, split overlap and hashes. Checksums verify integrity
against the manifest. Verify the archive's origin and SHA-256 independently before
running its code.

## Run in Colab

Open `finetune/colab_extraction_v4.ipynb` in Colab. Select a GPU runtime, upload
the ZIP as `/content/tenderai-v4-colab.zip`, and run the cells. The default runs
smoke training and a two-example validation comparison. Set `RUN_PILOT` to
true to run the 64-example pilot. Inspect the logs and validation results before
setting both `RUN_PILOT` and `RUN_FULL` to true. Each execution starts a new
runtime output directory. Full training uses two epochs, NF4 QLoRA, batch size
one and gradient accumulation of eight. The trainer evaluates and saves every
25 optimizer steps or the estimated stage length if shorter, and loads the
lowest validation-loss checkpoint. Limited training stages sample evenly
across the ordered training corpus. Full evaluation compares the base and
adapter on the synthetic test set with identical greedy decoding.

To resume an interrupted full run, preserve the complete output directory,
including `training_spec.json` and checkpoints, at its original absolute
runtime path. Set `FULL_RESUME` to the complete checkpoint directory and
`RUN_FULL` to true. The trainer checks data, code, versions and settings against
the saved specification. The notebook skips smoke and pilot for this explicit
resume. A checkpoint from before the first save does not exist. Download the
result ZIP only when desired by enabling `DOWNLOAD_RESULTS`. Colab runtime
storage is temporary. The result ZIP includes checkpoints and can be large.

## Review on real excerpts

The 22 reviewed real excerpts have been inspected during development. They
remain a development comparison, with no independent approved test set
established. After obtaining the V4 adapter, use a local pinned snapshot and
the same device, precision, prompt and decoding as the V3 baseline. For the
existing MPS baseline:

```sh
.venv/bin/python scripts/evaluate_real_extraction_v4.py --model-path /path/to/989aa7980e4cf806f80c7fef2b1adb7bc71aa306 --adapter /path/to/v4-adapter --device mps --out outputs/v4-real-eval
.venv/bin/python scripts/compare_real_extraction.py --candidate outputs/v4-real-eval/predictions.jsonl --out outputs/v4-real-eval/comparison.json
```

The real evaluation reads local reviewed data and writes local outputs. It
requires the original V3 baseline predictions for the comparison. CPU float32
runs are supported, but compare them only with a baseline run at the same
precision. Scores measure reference agreement and cannot establish eligibility.
The completed V4 run and real development comparison are summarized in
[V4 evaluation readiness](validation/V4-REAL-EXTRACTION-2026-12-17.md).
Independent review remains pending.

## Archived run compatibility

The completed V4 archive records the training-state module SHA-256 as
`88ce08f79f8daf6d4d016a3da3ea425c7f1b9de41ca509ce32e1c8e7e6281ed6`.
A trailing blank line was removed before this commit. This changes the
code signature used by resume validation. To resume that archived run,
use its original code bundle and verify its recorded hashes. The original
training-state bytes can also be recovered by appending one newline to
`finetune/training_state_v4.py` and checking the SHA-256 above.
