"""One local causal LM (CPU or CUDA) shared by answer generation and requirement extraction.

The fine-tuned LoRA adapter is optional. When it is loaded, ``chat(..., adapter=False)``
runs the same weights with the adapter switched off, i.e. the base model, so the app
needs one model in memory instead of two. Heavy imports are lazy.
"""
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEFAULT_BASE = os.environ.get('TENDERAI_BASE_MODEL', 'Qwen/Qwen2.5-1.5B-Instruct')
DEFAULT_ADAPTER = os.environ.get('TENDERAI_ADAPTER', str(ROOT / 'models/tenderai-adapter'))


class LocalModel:
    def __init__(self, base_model=DEFAULT_BASE, adapter=DEFAULT_ADAPTER, device=None):
        self.base_model, self.adapter, self.device = base_model, adapter, device
        self.tokenizer = self.model = None
        self.has_adapter = False

    def load(self):
        if self.model is not None:
            return self
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        device = self.device or ('cuda' if torch.cuda.is_available() else 'cpu')
        dtype = torch.float16 if device == 'cuda' else torch.float32
        self.tokenizer = AutoTokenizer.from_pretrained(self.base_model)
        model = AutoModelForCausalLM.from_pretrained(self.base_model, torch_dtype=dtype).to(device)
        if self.adapter and pathlib.Path(self.adapter, 'adapter_config.json').exists():
            from peft import PeftModel
            model = PeftModel.from_pretrained(model, self.adapter)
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
        if self.has_adapter and not adapter:
            with self.model.disable_adapter():
                return self._generate(messages, max_new_tokens)
        return self._generate(messages, max_new_tokens)

    def label(self, adapter):
        if adapter:
            return 'fine-tuned' if self.has_adapter else 'base (no adapter found)'
        return 'base'
