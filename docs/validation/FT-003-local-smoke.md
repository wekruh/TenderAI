# FT-003 local adapter smoke test

On 2026-12-16, the supplied v2 archive was unpacked locally into the Git-ignored
`models/tenderai-adapter/` directory. Its configuration identifies
Qwen/Qwen2.5-1.5B-Instruct, PEFT LoRA, rank 16 and alpha 32. The SHA-256 of
`adapter_model.safetensors` was
`a2c760de8f8c31bc6594e3f8c52b6e23624b5de37aa24270972341711541aa0f`.
The archive was CRC-checked. The hash identifies the supplied file; it does not
independently establish training provenance.

The app's `LocalModel` and `RequirementExtractor` loaded the adapter on CPU
and ran the first `data/finetune/test_real.jsonl` excerpt with the adapter
enabled and disabled, using the same prompt and greedy decoding, with a
180-token limit. The adapter loaded successfully. The fine-tuned output passed
schema validation in 29.76 s. The base output failed validation in 39.51 s
because `equivalent_accepted` appeared as a field. This is a single local
integration check. The 22-excerpt comparison and its limitations are recorded
in [run 2](../../results/run2/README.md). No browser interaction or independent
human approval was performed in this smoke test.

Reproduce after installing `requirements-model.txt` and placing the adapter
in the ignored directory as described in [the setup guide](../../finetune/README.md).

```bash
python - <<'PY'
from core.models.local_model import LocalModel
from core.extraction.model_extractor import RequirementExtractor
from pathlib import Path
import json
row = json.loads(Path('data/finetune/test_real.jsonl').read_text().splitlines()[0])
excerpt = row['messages'][1]['content'].split('\n', 1)[-1]
model = LocalModel().load()
assert model.has_adapter
extractor = RequirementExtractor(model=model, max_new_tokens=180)
for enabled in (True, False):
    result = extractor.extract(excerpt, use_adapter=enabled)
    print(result['model'], result['seconds'], result['errors'], result['parsed'])
PY
python -m unittest discover -s tests -v
python scripts/validate_tasks.py
```

The unit suite passed 123 tests and task validation reported 38 tasks,
14 requirements and 0 errors in the local virtual environment. Model weights
and local cache are excluded from Git. FT-003 still requires PR review and
merge under the project workflow.
