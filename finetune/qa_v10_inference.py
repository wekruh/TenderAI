"""Sequential base/tuned views for paired V10 QA evaluation. No app defaults."""


class AdapterView:
    """Route the QA method's chat calls through one shared model sequentially.

    Do not use the two views concurrently. PEFT toggles the adapter on the
    shared model during each base call.
    """
    def __init__(self, model, enabled):
        self.model = model
        self.enabled = enabled

    def chat(self, messages, adapter=False, max_new_tokens=320):
        return self.model.chat(messages, adapter=self.enabled, max_new_tokens=max_new_tokens)


def load_v10(base_path, adapter_path):
    """Load the pinned base and candidate adapter once for paired evaluation."""
    from pathlib import Path
    import json
    from .train_v10 import verify_base
    from .qa_v10_data import digest
    from core.models.local_model import NF4LocalModel

    base, adapter = verify_base(base_path), Path(adapter_path).resolve()
    if not all((adapter / name).is_file() for name in ('adapter_config.json', 'adapter_model.safetensors')):
        raise ValueError('Local V10 adapter required')
    info = json.loads((adapter.parent / 'run_info.json').read_text(encoding='utf8'))
    if not info.get('nonzero_lora_b') or digest(adapter / 'adapter_model.safetensors') != info.get('adapter_sha256'):
        raise ValueError('V10 adapter hash mismatch')
    model = NF4LocalModel(str(base), str(adapter), device='cuda').load()
    if not model.has_adapter:
        raise RuntimeError('Adapter did not load')
    return AdapterView(model, False), AdapterView(model, True)
