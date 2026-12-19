"""Completion-only Qwen logits for the bounded, batch-one V10 pilot."""
import torch
from torch.nn import functional as F

from .train import FiniteTrainer


class CompletionTrainer(FiniteTrainer):
    def compute_loss(self, model, inputs, return_outputs=False, num_items_in_batch=None):
        labels = inputs['labels']
        if labels.ndim != 2 or labels.shape[0] != 1 or labels[0, 0].item() != -100:
            raise ValueError('V10 requires batch size one and a masked first token')
        targets = labels[0, 1:]
        positions = torch.nonzero(targets != -100, as_tuple=True)[0]
        if not positions.numel():
            raise ValueError('No supervised completion tokens')
        model_inputs = {k: v for k, v in inputs.items() if k != 'labels'}
        outputs = model(**model_inputs, logits_to_keep=positions, return_dict=True)
        logits = outputs.logits[0].float()
        selected_targets = targets[positions]
        if num_items_in_batch is None:
            loss = F.cross_entropy(logits, selected_targets)
        else:
            loss = F.cross_entropy(logits, selected_targets, reduction='sum') / num_items_in_batch
        if not torch.isfinite(loss.detach()).all().item():
            raise FloatingPointError('Non-finite completion loss')
        return (loss, {'loss': loss}) if return_outputs else loss
