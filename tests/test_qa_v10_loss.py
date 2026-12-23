import importlib.util
import unittest


@unittest.skipUnless(importlib.util.find_spec('torch') and importlib.util.find_spec('transformers'),
                     'torch and transformers required')
class CompletionLossTests(unittest.TestCase):
    def test_matches_full_qwen_loss_and_gradients(self):
        import torch
        from transformers import Qwen2Config, Qwen2ForCausalLM
        from peft import LoraConfig, get_peft_model
        from finetune.qa_v10_loss import CompletionTrainer
        torch.manual_seed(17)
        config = Qwen2Config(vocab_size=43, hidden_size=32, intermediate_size=64,
                             num_hidden_layers=2, num_attention_heads=4, num_key_value_heads=2,
                             max_position_embeddings=64, use_cache=False, attention_dropout=0.0)
        model = get_peft_model(Qwen2ForCausalLM(config), LoraConfig(
            r=2, lora_alpha=4, target_modules=['q_proj', 'v_proj'], task_type='CAUSAL_LM')).eval()
        ids = torch.tensor([[1, 2, 3, 4, 5, 6, 7, 8]])
        labels = torch.tensor([[-100, -100, -100, 4, 5, -100, 7, 8]])
        inputs = dict(input_ids=ids, attention_mask=torch.ones_like(ids), labels=labels)
        full = model(**inputs).loss
        full.backward()
        expected = {n: p.grad.clone() for n, p in model.named_parameters() if p.grad is not None}
        model.zero_grad()
        trainer = CompletionTrainer.__new__(CompletionTrainer)
        loss, outputs = trainer.compute_loss(model, inputs, return_outputs=True)
        self.assertEqual(set(outputs), {'loss'})
        torch.testing.assert_close(loss, full)
        loss.backward()
        for name, param in model.named_parameters():
            if name in expected:
                torch.testing.assert_close(param.grad, expected[name], atol=1e-6, rtol=1e-5)
        scaled = trainer.compute_loss(model, inputs, num_items_in_batch=torch.tensor(8))
        torch.testing.assert_close(scaled, full.detach() / 2)

    def test_rejects_empty_completion(self):
        import torch
        from finetune.qa_v10_loss import CompletionTrainer
        trainer = CompletionTrainer.__new__(CompletionTrainer)
        with self.assertRaisesRegex(ValueError, 'No supervised'):
            trainer.compute_loss(None, {'labels': torch.tensor([[-100, -100]])})
