import unittest
from types import SimpleNamespace
from unittest.mock import patch

from core.models.local_model import NF4LocalModel


class NF4LoaderTests(unittest.TestCase):
    def test_cuda_required_before_loading(self):
        torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
        with patch.dict('sys.modules', {'torch': torch}):
            with self.assertRaisesRegex(RuntimeError, 'CUDA'):
                NF4LocalModel('base', 'adapter', device='cuda').load()

    def test_loaded_model_reused(self):
        model = NF4LocalModel('base', 'adapter', device='cuda')
        model.model = object()
        self.assertIs(model.load(), model)


if __name__ == '__main__':
    unittest.main()
