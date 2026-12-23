"""Opt-in C+ source QA. Keep the existing A answer whenever it is supported."""
import hashlib
import json
from pathlib import Path
import re

from core.generation.answer import generate_answer
from core.generation.experimental_grounded import generate_b
from core.generation.experimental_fallback import generate_c_plus

MANIFEST_SHA256 = 'da50cc92b33bb74eb5164b2674215e04c28fa0a0ca8df728190d54aa430c30fc'
BASE_REVISION = 'aa8e72537993ba99e69dfaafa59ed015b17504d1'


def combined_base(base):
    """Require the locally prepared, pinned low-memory base for C+."""
    folder = Path(base).expanduser()
    manifest = folder / 'reshard_manifest.json'
    if not folder.is_dir() or not manifest.is_file():
        raise ValueError('A verified local sharded base model path is required for C+.')
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != MANIFEST_SHA256:
        raise ValueError('The C+ base model manifest digest does not match.')
    info = json.loads(data)
    if info.get('source_revision') != BASE_REVISION or not info.get('exact_tensor_comparison'):
        raise ValueError('The C+ base model revision could not be verified.')
    return str(folder)


def generate_combined_answer(model, question, hits):
    """Run the validated single-procedure path using at most five hits.

    Comparison questions retain the existing answer path because the fallback
    selects one source window and cannot establish a complete comparison.
    """
    hits = hits[:5]
    a = generate_answer(model, question, hits, 'advanced')
    procedures = {h.get('procedure_id') for h in hits if h.get('procedure_id')}
    if (len(procedures) > 1 or re.match(r'^\s*compare\b', question, re.I)
            or (not a.get('insufficient', True) and not a.get('unsupported', True)
                and a.get('valid_citations'))):
        return a
    b = generate_b(model, question, hits)
    return generate_c_plus(model, question, hits, a, b)
