"""Checks for safe V4 checkpoint resumption."""
import json
import pathlib


def validate_resume(out, signature, resume):
    """Reject accidental overwrites and incompatible checkpoint resumes."""
    marker = out / 'training_spec.json'
    if resume:
        checkpoint = pathlib.Path(resume).resolve()
        if checkpoint.parent != (out / 'checkpoints').resolve() or not checkpoint.is_dir():
            raise ValueError('Resume checkpoint must be inside output/checkpoints')
        if not marker.is_file() or json.loads(marker.read_text()) != signature:
            raise ValueError('Resume configuration or data changed')
        if not (checkpoint / 'trainer_state.json').is_file():
            raise ValueError('Incomplete checkpoint')
    elif out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('Output must be new or empty; use --resume for a checkpoint')
    return str(pathlib.Path(resume).resolve()) if resume else None
