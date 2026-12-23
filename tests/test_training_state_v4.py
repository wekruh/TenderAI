import json
import pathlib
import tempfile
import unittest

from finetune.training_state_v4 import validate_resume


class TrainingStateTests(unittest.TestCase):
    def test_resume_requires_matching_spec_and_complete_checkpoint(self):
        with tempfile.TemporaryDirectory() as temp:
            out = pathlib.Path(temp) / 'full'
            spec = {'revision': 'pinned', 'seed': 42}
            self.assertIsNone(validate_resume(out, spec, None))
            out.mkdir()
            (out / 'training_spec.json').write_text(json.dumps(spec))
            with self.assertRaises(ValueError):
                validate_resume(out, spec, None)
            checkpoint = out / 'checkpoints' / 'checkpoint-25'
            checkpoint.mkdir(parents=True)
            with self.assertRaises(ValueError):
                validate_resume(out, spec, checkpoint)
            (checkpoint / 'trainer_state.json').write_text('{}')
            self.assertEqual(validate_resume(out, spec, checkpoint), str(checkpoint.resolve()))
            with self.assertRaises(ValueError):
                validate_resume(out, {'seed': 43}, checkpoint)
            with self.assertRaises(ValueError):
                validate_resume(out, spec, out)
