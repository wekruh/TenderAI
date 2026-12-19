# V7-A low-memory loading on Windows

The original three-shard Qwen3 snapshot exhausted system RAM during loading.
The successful run used a lossless 72-shard local copy. Preparation verifies
the pinned source hashes and compares every tensor for exact equality. Groups
target 128 MiB, with an exception for individual tensors larger than that.
The manifest records file hashes. The smoke loader verifies the derived files
and pinned source metadata before loading the local NF4 model and V7-A adapter.
Keep all weights and logs outside Git.

Run from the repository root in PowerShell using the existing environment.
These commands assume the pinned snapshot and adapter already exist locally.
Check free disk space for another full copy and available RAM before starting.
The monitor requires working NVIDIA telemetry even for preparation, stops at
85°C, above 90% system RAM, or at 35 GiB free disk, and terminates only its own
Windows job on failure. Do not reuse log names or overwrite an existing copy.

```powershell
$py = "$env:LOCALAPPDATA/TenderAI-v5/venv/Scripts/python.exe"
$rev = '1cfa9a7208912126459214e8b04321603b3df60c'
$src = "$env:LOCALAPPDATA/TenderAI-alternatives/cache/models--Qwen--Qwen3-4B/snapshots/$rev"
$out = "$env:LOCALAPPDATA/TenderAI-v7-reproduction/sharded/$rev"
$adapter = "$env:LOCALAPPDATA/TenderAI-v7-A/full/adapter"
$logDir = "$env:LOCALAPPDATA/TenderAI-v7-reproduction"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
& $py scripts/monitor_gpu_job.py --duration-minutes 25 --log "$logDir/prepare.jsonl" --disk $logDir -- $py -m finetune.reshard_v7 --source $src --output $out
if ($LASTEXITCODE -ne 0) { throw 'Preparation failed; inspect the log and partial output before retrying.' }
& $py scripts/monitor_gpu_job.py --duration-minutes 15 --log "$logDir/smoke.jsonl" --disk $logDir -- $py -m finetune.load_v7_sharded --model $out --adapter $adapter
if ($LASTEXITCODE -ne 0) { throw 'Smoke failed; inspect the log before retrying.' }
```

For the existing verified copy, use
`$env:LOCALAPPDATA/TenderAI-reserved-infer/sharded/$rev` as `$out` and skip
preparation. The smoke generates up to 32 tokens and is not a quality benchmark.
The earlier exploratory inference used the same sharded weights, with resource
telemetry and results recorded in the [exploratory report](RESERVED-PROPOSALS-EXPLORATORY-2026-12-19.md).
