"""Load the local QA adapter for evaluation with a bounded GPU memory footprint."""
from core.models.local_model import LocalModel, DEFAULT_BASE


def load_qa_model(adapter):
    import torch
    from peft import PeftModel
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if not torch.backends.mps.is_available():
        return LocalModel(adapter=str(adapter)).load()
    model = LocalModel(adapter=str(adapter), device='mps')
    model.tokenizer = AutoTokenizer.from_pretrained(DEFAULT_BASE, local_files_only=True)
    base = AutoModelForCausalLM.from_pretrained(DEFAULT_BASE, dtype=torch.float16, local_files_only=True)
    model.model = PeftModel.from_pretrained(base, str(adapter)).to('mps').eval()
    model.has_adapter = True
    return model
