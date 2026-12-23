# V5 Windows training evidence

The pinned Qwen2.5-3B-Instruct revision
`aa8e72537993ba99e69dfaafa59ed015b17504d1` was verified against
the repository's snapshot hashes. Training used the unchanged V4 synthetic
splits, with LF line endings in a local copy. The checkout used CRLF.
No real development examples were used for training. Missing procedure IDs
prevent a complete procedure independence check.

## Environment and execution

Windows 11 Pro, Ryzen 5 7600, RTX 4060 8188 MiB, NVIDIA driver
617.42, 15.2 GiB system RAM. Python 3.11.15, PyTorch 2.7.1+cu128,
Transformers 4.51.3, PEFT 0.15.2, bitsandbytes 0.45.5 and
Accelerate 1.6.0 were installed in an isolated environment.
The low-VRAM profile retains gradient checkpointing, NF4 double
quantization, batch size 1, accumulation 8, sequence limit 1536,
LoRA rank 16 and learning rate 0.0001. The default Colab profile
retains its 10 GiB guard.

The smoke and 64-example pilot succeeded. Pilot checkpoint 8 was
loaded successfully in a resume invocation at the end of the pilot.
The first full attempt exited with native access violation 0xC0000005
during shard loading, before training. A fresh retry completed 502
optimizer steps across two epochs on 2010 training and 46 validation
examples, with zero examples skipped for length.

| Measurement | Result |
|---|---|
| Training time | 4554.7 s |
| Training loss | 0.0199831 |
| Best validation loss | 0.00132349 |
| Selected checkpoint | 400 |
| Peak PyTorch GPU allocation | 5.07 GB |
| Sampled total GPU usage | 7867 MiB |
| Sampled system RAM used | 13.79 GB |
| Sampled training process RSS | 2.53 GB |

All 504 exported adapter tensors matched checkpoint 400 exactly.
All 252 LoRA B tensors contained nonzero values. The exported adapter
includes LICENSE and NOTICE. Logs, checkpoints and monitor results are
local under `%LOCALAPPDATA%/TenderAI-v5/full-retry` and
`full-retry-monitor.json`; weights are excluded from Git.

## Verification

The training command used `python -m finetune.train_v5` with
`--profile low-vram --stage full`, the pinned local snapshot, LF
data copy, new output directory, and completed smoke and pilot outputs.
The run's `training_spec.json`, `run_info.json` and
`training_log.json` retain the configuration and measurements.
The 13 V5 tests passed in a temporary source copy with LF data.
The original verifier failed on the CRLF checkout. The verifier now
accepts normalized line endings while retaining the pinned content hashes.
The full Windows regression passed after this change.

## Resume compatibility

The verifier was subsequently updated to accept CRLF data. This changes
the source hash recorded in the completed run. A separate local
`%LOCALAPPDATA%/TenderAI-v5/resume-source` copy preserves the exact
training source used for this run, including the original verifier.
All five source hashes matched `full-retry/training_spec.json`.
The original data verifier and resume configuration validation passed
against the LF data copy and checkpoint 400. No further training was
performed. To resume if needed, run the module from this source directory
using the same environment, LF data, snapshot, profile, stage and output
directory, with `--resume` pointing to a complete checkpoint within
that output's checkpoints directory. Preserve the recorded source and
dependency versions. A changed source or configuration is rejected.
