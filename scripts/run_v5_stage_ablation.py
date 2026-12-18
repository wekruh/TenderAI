"""Controlled V5 F stage ablations with unchanged scoring."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts import run_v5_inference_experiment as runner


def configure(variant):
    original = runner.messages_for

    def messages_for(method, messages, demos=(), spans=()):
        if variant == 'no_spans':
            return original('A', messages)
        if variant == 'spans_only':
            restricted = [dict(m) for m in messages]
            restricted[-1]['content'] = 'Excerpt:\n' + '\n'.join(spans)
            return original('F', restricted, demos, spans)
        raise ValueError(variant)

    runner.messages_for = messages_for


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--variant', required=True, choices=['no_spans', 'spans_only'])
    args, rest = parser.parse_known_args()
    configure(args.variant)
    sys.argv = [sys.argv[0], '--method', 'F', *rest]
    runner.main()
