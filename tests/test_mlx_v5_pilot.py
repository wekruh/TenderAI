"""Check PEFT key conversion without requiring MLX."""
import unittest

from scripts.train_mlx_v5_pilot import peft_key


class MlxPilotTests(unittest.TestCase):
    def test_projection_mapping(self):
        self.assertEqual(peft_key('model.layers.12.self_attn.q_proj:lora_a'),
                         'base_model.model.model.layers.12.self_attn.q_proj.lora_A.weight')
        self.assertEqual(peft_key('model.layers.0.mlp.down_proj:lora_b'),
                         'base_model.model.model.layers.0.mlp.down_proj.lora_B.weight')

    def test_reject_unexpected_parameters(self):
        for name in ('model.layers.0.mlp.unknown:lora_a', 'model.layers.0.self_attn.q_proj:weight'):
            with self.assertRaises(ValueError):
                peft_key(name)
