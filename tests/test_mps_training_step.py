import importlib.util
import unittest
from types import SimpleNamespace

from finetune.train_mps_smoke import train_step


@unittest.skipUnless(importlib.util.find_spec('torch'), 'PyTorch is optional')
class TrainingStepTests(unittest.TestCase):
    def setUp(self):
        import torch

        class ScalarModel(torch.nn.Module):
            def __init__(self, mode):
                super().__init__()
                self.weight = torch.nn.Parameter(torch.tensor(0.0))
                self.mode = mode

            def forward(self):
                if self.mode == 'infinite_gradient':
                    loss = self.weight.sqrt()
                elif self.mode == 'nan_loss':
                    loss = self.weight * float('nan')
                else:
                    loss = (self.weight - 2).square()
                return SimpleNamespace(loss=loss)

        self.torch = torch
        self.model_class = ScalarModel

    def test_finite_step_updates_parameters(self):
        model = self.model_class('finite')
        optimizer = self.torch.optim.SGD(model.parameters(), lr=0.1)
        self.assertEqual(train_step(model, {}, optimizer, self.torch), 4.0)
        self.assertGreater(model.weight.item(), 0)

    def test_nonfinite_gradient_does_not_step(self):
        model = self.model_class('infinite_gradient')
        optimizer = self.torch.optim.AdamW(model.parameters(), lr=0.1)
        with self.assertRaises(RuntimeError):
            train_step(model, {}, optimizer, self.torch)
        self.assertEqual(model.weight.item(), 0)
        self.assertFalse(optimizer.state)

    def test_nonfinite_loss_does_not_step(self):
        model = self.model_class('nan_loss')
        optimizer = self.torch.optim.AdamW(model.parameters(), lr=0.1)
        with self.assertRaisesRegex(RuntimeError, 'Non-finite loss'):
            train_step(model, {}, optimizer, self.torch)
        self.assertEqual(model.weight.item(), 0)
        self.assertFalse(optimizer.state)


if __name__ == '__main__':
    unittest.main()
