# V7 Qwen3 training

## V7-A

Qwen3-4B revision `1cfa9a7208912126459214e8b04321603b3df60c`
was loaded locally in NF4. Snapshot file hashes were checked against the
[official model revision](https://huggingface.co/Qwen/Qwen3-4B/tree/1cfa9a7208912126459214e8b04321603b3df60c).
The non-thinking chat template was used for supervised encoding.
The unchanged V4 corpus supplied 2,010 training and 46 validation rows.
No rows were skipped for length. The separate 46 test rows were excluded
from training and checkpoint selection.

| Setting or measurement | Value |
|---|---:|
| Epochs configured | 2 |
| Batch / accumulation | 1 / 8 |
| Learning rate | 0.0001 |
| LoRA rank / alpha | 16 / 32 |
| Training time | 5,781.9 s |
| Training loss | 0.02081 |
| Best validation loss | 0.001086 |
| Best checkpoint | 400 |
| Peak allocated GPU memory | 6.10 GB |
| Sampled device peak | 7,668 MiB |
| Sampled GPU temperature peak | 70°C |
| Sampled RAM peak | 78.0% |
| Sampled minimum free disk | 130,120,978,432 bytes |

Smoke, pilot and full runs exited successfully. The pilot used 64 training
rows and completed in 135.6 s. The monitor sampled every five seconds and
recorded no stop reason. Transient peaks may be missed. CPU comparison
confirmed that all 504 exported tensors equal checkpoint 400 and all
252 LoRA B tensors are nonzero. LICENSE and NOTICE were present.

Local evidence is under `%LOCALAPPDATA%/TenderAI-v7-A`, including
`full/run_info.json`, `full/training_log.json` and
`full-telemetry.jsonl`. Weights and raw outputs remain outside Git.
Validation loss uses synthetic data. Real performance requires the
separate frozen F evaluation.

## V7-B continuation

The continuation trainer loads the completed V7-A adapter and combines
700 authored synthetic hard rows with 700 evenly spaced V4 training
replay rows. It uses one epoch, learning rate 0.00002, batch 1 and
accumulation 8. The existing 46 validation rows select checkpoints.
The separate 48-row diagnostic is reserved for post-training assessment.
The hard corpus hash is pinned in `training_state_v7b.py`.
Continuation requires successful V7-A evaluation and independent data
clearance. No V7-B run is implied by this plan.

## V7-B completed

The smoke and pilot gates passed. The full continuation used 1,400
training rows and 46 validation rows with no length skips. It completed
in 2,036.8 seconds. Training loss was 0.004073 and best validation loss
was 0.0008852 at checkpoint 50. Peak allocated GPU memory was 6.09 GB.

The monitor sampled 72°C, 7,922 MiB device usage and 71.3% RAM at
their respective peaks. Minimum sampled free disk was 127,732,953,088
bytes. No stop reason occurred. The 504 exported tensors matched
checkpoint 50, and all 504 differed from the V7-A parent. LICENSE and
NOTICE were present. These checks ran on CPU after training.

Local evidence is under `%LOCALAPPDATA%/TenderAI-v7-B`. Synthetic
validation loss does not establish performance on real documents.
The frozen real, historical synthetic and separate diagnostic
evaluations are reported separately.
