# V6-A training evidence

The V6-A run used only the pinned synthetic corpus described in
[the data release](V6-A-SYNTHETIC-DATA.md). The 22 real development excerpts
and unreviewed drafts were excluded from training. Historical rows lack
complete procedure metadata, so full historical procedure independence
cannot be established.

## Execution

Qwen2.5-3B-Instruct revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`
was trained with NF4 double quantization and LoRA rank 16, alpha 32,
dropout 0.05. Batch size was 1, accumulation 8, maximum sequence length
1536, learning rate 0.0001 and seed 42. The cosine schedule used gradient
checkpointing and validation-loss checkpoint selection.

The smoke and 64-example pilot passed before the full run. The pilot took
117.4 seconds and recorded loss 0.250215 and validation loss 0.131717.
The full run was configured for two epochs and completed 624 optimizer
steps. The trainer reported epoch 1.9952 at its final step. The corpus
contained 2,500 training and 100 validation examples. No examples
exceeded the token limit.

| Measurement | Full run |
|---|---|
| Runtime | 6174.7 s |
| Training loss | 0.0149777 |
| Best validation loss | 0.00274737 |
| Best checkpoint | 275 |
| Peak PyTorch GPU allocation | 5.06 GB |
| Sampled peak GPU usage | 7853 MiB |
| Sampled peak GPU temperature | 69 °C |
| Sampled peak system RAM usage | 89.0% |
| Sampled minimum free disk | 135217946624 bytes |

The RTX 4060 run exited successfully. The Windows job monitor sampled
resources every five seconds, with an 85 °C temperature limit, 90% RAM
limit, 35 GiB disk reserve and the approved deadline. No stop reason
was recorded. Sampled peaks may miss short transients.

The exported adapter matched all 504 tensors in checkpoint 275.
All 252 LoRA B tensors had nonzero values. LICENSE and NOTICE were
present. The validation loss is from synthetic examples and does not
establish real-document accuracy.

## Reproduction

The run and telemetry remain local in
`%LOCALAPPDATA%/TenderAI-v6-A`. The recorded `training_spec.json`,
`run_info.json`, `training_log.json` and `full-telemetry.jsonl` retain
the run evidence. The corpus manifest is pinned to
`14cf688b71d399c0e881ea1b785767a95e6f5885f4cdb5e2b744bede8c7dd11d`.
Run smoke and pilot in new output directories before full training.
Use the [monitor](../../scripts/monitor_gpu_job.py) for each stage.
The trainer requires matching source, dependency and data hashes for
resume and checks the prior stage outputs. Keep the recorded source
and environment if resumption is needed.
