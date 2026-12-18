"""Frozen source-grounding prompt variants for V5 F inference."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_v5_inference_experiment as runner

EXTRACTION = (
    "Check each numeric threshold against the excerpt. Preserve currency, units, "
    "time windows and the distinction between exactly, at least and at most. "
    "Use AND only for cumulative requirements and OR for alternatives. "
    "Do not infer missing thresholds or conflate examples with requirements."
)
IDENTIFICATION = (
    "Scan the entire excerpt clause by clause for omitted requirements, "
    "including alternatives, exceptions and numeric thresholds. Include exact "
    "verbatim spans covering each condition and its qualifiers."
)
REVIEW = (
    "Before returning JSON, revisit the full excerpt for a checkable condition "
    "omitted from your draft. Add it only when explicitly supported. Remove "
    "conditions that are merely examples or unsupported assumptions. Preserve "
    "alternatives and required qualifiers."
)

def configure(variant):
    original = runner.messages_for
    def messages_for(*args, **kwargs):
        messages = original(*args, **kwargs)
        extra = EXTRACTION if variant == 'numeric' else REVIEW if variant == 'review' else ''
        messages[0]['content'] += '\n' + extra
        return messages
    runner.messages_for = messages_for
    if variant == 'coverage':
        runner.IDENTIFY += '\n' + IDENTIFICATION

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--variant', required=True, choices=['numeric', 'coverage', 'review'])
    args, rest = parser.parse_known_args()
    configure(args.variant)
    sys.argv = [sys.argv[0], '--method', 'F', *rest]
    runner.main()


