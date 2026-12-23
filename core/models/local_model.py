"""One local causal LM shared by answer generation and requirement extraction.

The fine-tuned LoRA adapter is optional. When it is loaded, ``chat(..., adapter=False)``
runs the same weights with the adapter switched off, i.e. the base model, so the app
needs one model in memory instead of two. Heavy imports are lazy.
"""
import os
import pathlib
import json
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_BASE = os.environ.get('TENDERAI_BASE_MODEL', 'Qwen/Qwen2.5-1.5B-Instruct')
DEFAULT_ADAPTER = os.environ.get('TENDERAI_ADAPTER', str(ROOT / 'models/tenderai-adapter'))
V3_ADAPTER = str(ROOT / 'models/tenderai-v3')
V3_BASE = 'Qwen/Qwen2.5-1.5B-Instruct'
V3_REVISION = '989aa7980e4cf806f80c7fef2b1adb7bc71aa306'


def resolve_device(requested, torch):
    """Resolve an explicit device without silently falling back to CPU."""
    if requested in (None, 'auto'):
        return 'cuda' if torch.cuda.is_available() else 'cpu'
    if requested == 'cpu':
        return requested
    if requested == 'cuda':
        if not torch.cuda.is_available():
            raise ValueError('CUDA is not available in this environment.')
        return requested
    if requested == 'mps':
        backend = getattr(getattr(torch, 'backends', None), 'mps', None)
        if backend is None or not backend.is_available():
            raise ValueError('MPS is not available in this environment.')
        return requested
    raise ValueError(f'Unknown model device: {requested}')


def adapter_base_path(base_model, adapter):
    """Validate an explicitly requested adapter and resolve pinned local weights."""
    if not adapter:
        return base_model
    folder = pathlib.Path(adapter).expanduser()
    config_path = folder / 'adapter_config.json'
    if not config_path.is_file():
        raise FileNotFoundError(f'Adapter configuration not found: {config_path}')
    if not any((folder / name).is_file() for name in ('adapter_model.safetensors', 'adapter_model.bin')):
        raise FileNotFoundError(f'Adapter weights not found: {folder}')
    config = json.loads(config_path.read_text(encoding='utf-8'))
    is_v3 = folder.resolve() == pathlib.Path(V3_ADAPTER).resolve()
    revision = config.get('revision')
    if is_v3 and (revision != V3_REVISION or config.get('base_model_name_or_path') != V3_BASE):
        raise ValueError('The V3 adapter base model or revision does not match the expected value.')
    if not revision:
        return base_model
    if not isinstance(revision, str) or not re.fullmatch(r'[0-9a-fA-F]{40}', revision):
        raise ValueError('The adapter revision must be a full commit ID.')
    expected = config.get('base_model_name_or_path')
    local = pathlib.Path(base_model).expanduser()
    if local.is_dir():
        if local.resolve().name.lower() != revision.lower():
            raise ValueError('The local base model directory does not match the adapter pinned revision.')
        return str(local)
    if not expected or base_model != expected:
        raise ValueError('The base model does not match the model recorded by the adapter.')
    from huggingface_hub import snapshot_download
    try:
        return snapshot_download(repo_id=expected, revision=revision, local_files_only=True)
    except (OSError, ValueError) as exc:
        raise FileNotFoundError(f'The pinned base model revision was not found in the local cache: {revision}') from exc


class LocalModel:
    def __init__(self, base_model=DEFAULT_BASE, adapter=DEFAULT_ADAPTER, device=None):
        self.base_model, self.adapter, self.device = base_model, adapter, device
        self.tokenizer = self.model = None
        self.has_adapter = False

    def load(self):
        if self.model is not None:
            return self
        base_path = adapter_base_path(self.base_model, self.adapter)
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        device = resolve_device(self.device, torch)
        dtype = torch.float16 if device == 'cuda' else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained(base_path)
        model = AutoModelForCausalLM.from_pretrained(base_path, torch_dtype=dtype).to(device)
        if self.adapter:
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, str(pathlib.Path(self.adapter).expanduser()))
            self.has_adapter = True
        model.eval()
        self.model, self.device = model, device
        return self

    def _generate(self, messages, max_new_tokens):
        import torch
        tok = self.tokenizer
        prompt = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        enc = tok(prompt, return_tensors='pt', add_special_tokens=False).to(self.device)
        with torch.no_grad():
            out = self.model.generate(input_ids=enc['input_ids'], attention_mask=enc['attention_mask'],
                                      max_new_tokens=max_new_tokens, do_sample=False, temperature=None,
                                      top_p=None, top_k=None, pad_token_id=tok.pad_token_id or tok.eos_token_id)
        return tok.decode(out[0][enc['input_ids'].shape[1]:], skip_special_tokens=True)

    def chat(self, messages, adapter=False, max_new_tokens=320):
        """Greedy completion. ``adapter=True`` uses the fine-tuned adapter when one is loaded."""
        self.load()
        if adapter and not self.has_adapter:
            raise RuntimeError('An adapter was requested but not loaded.')
        if self.has_adapter and not adapter:
            with self.model.disable_adapter():
                return self._generate(messages, max_new_tokens)
        return self._generate(messages, max_new_tokens)

    def label(self, adapter):
        if adapter:
            return 'fine-tuned' if self.has_adapter else 'base (no adapter found)'
        return 'base'


class NF4LocalModel(LocalModel):
    """Explicit CUDA-only, locally cached NF4 loader for experimental inference."""

    def load(self):
        if self.model is not None:
            return self
        import torch
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA is required for NF4.')
        base_path = adapter_base_path(self.base_model, self.adapter)
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        try:
            import bitsandbytes  # noqa: F401
        except ImportError as exc:
            raise RuntimeError('bitsandbytes must be installed for NF4.') from exc
        self.tokenizer = AutoTokenizer.from_pretrained(base_path, local_files_only=True)
        quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type='nf4',
                                   bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)
        model = AutoModelForCausalLM.from_pretrained(
            base_path, local_files_only=True, quantization_config=quant, device_map={'': 0})
        if self.adapter:
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, str(pathlib.Path(self.adapter).expanduser()),
                                              local_files_only=True)
            self.has_adapter = True
        self.model, self.device = model.eval(), 'cuda'
        return self
