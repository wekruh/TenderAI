import importlib.util
import json
import pathlib
import unittest
from unittest.mock import patch

AVAILABLE = all(importlib.util.find_spec(name) is not None for name in ('torch', 'transformers', 'peft'))
ROOT = pathlib.Path(__file__).resolve().parents[1]


def example(text, procedure=None, target=None, template=None):
    target = target or {'type': 'other', 'scope': 'unknown', 'mandatory': 'unclear', 'expression': None}
    meta = {'origin': 'real_document' if procedure else 'synthetic_template'}
    if procedure:
        meta['procedure'] = procedure
    if template:
        meta['template'] = template
    return {'messages': [{'role': 'system', 'content': 'Extract'},
                         {'role': 'user', 'content': text},
                         {'role': 'assistant', 'content': json.dumps(target)}], 'metadata': meta}


@unittest.skipUnless(AVAILABLE, 'Training dependencies are optional')
class TrainingTests(unittest.TestCase):
    def test_v3_splits_and_real_holdout_are_disjoint(self):
        from finetune.train import check_splits, read_jsonl
        data = ROOT / 'data/finetune/v3'
        splits = {split: read_jsonl(data / f'{split}.jsonl')
                  for split in ('train', 'valid', 'test_synthetic')}
        splits['heldout_real'] = read_jsonl(ROOT / 'data/finetune/test_real.jsonl')
        self.assertEqual([len(splits[s]) for s in splits], [1046, 46, 46, 22])
        check_splits(splits)

    def test_overlap_and_invalid_training_target_rejected(self):
        from finetune.train import check_splits
        for train, valid in (
            (example('Same text'), example(' same   TEXT ')),
            (example('First', procedure='P/1'), example('Second', procedure='p/1')),
            (example('First', template='t1'), example('Second', template='t1')),
            (example('First', target={'type': 'invalid'}), example('Second')),
        ):
            with self.subTest(train=train['messages'][1]['content']):
                with self.assertRaises(ValueError):
                    check_splits({'train': [train], 'valid': [valid]})

    def test_heldout_targets_are_not_used(self):
        from finetune.train import check_splits
        held = example('Held-out input')
        held['messages'][-1]['content'] = 'not a target'
        check_splits({'train': [example('Training')], 'valid': [example('Validation')], 'heldout': [held]})

    def test_nonfinite_gradient_and_loss_stop_training(self):
        import torch
        from finetune.train import check_gradients, FiniteTrainer
        model = torch.nn.Linear(2, 1)
        model(torch.ones(1, 2)).sum().backward()
        check_gradients(model)
        model.weight.grad[0, 0] = float('inf')
        with self.assertRaises(FloatingPointError):
            check_gradients(model)
        with patch('transformers.Trainer.compute_loss', return_value=torch.tensor(float('nan'))):
            with self.assertRaises(FloatingPointError):
                FiniteTrainer.__new__(FiniteTrainer).compute_loss(model, {})

    def test_token_prefix_must_match(self):
        from finetune.train import encode

        class Tokenizer:
            def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=False):
                return 'prompt' if add_generation_prompt else 'promptanswer'

            def __call__(self, text, add_special_tokens=False):
                return {'input_ids': [1] if text == 'prompt' else [2, 3]}

        with self.assertRaises(ValueError):
            encode(Tokenizer(), [], 10)


if __name__ == '__main__':
    unittest.main()
