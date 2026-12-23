"""Conservative formatting-only sensitivity analysis for the frozen V1 rubric.

No reference edits, qualifier removal, operator changes or semantic inference.
V1 remains the primary historical metric.
"""
from copy import deepcopy

from .metrics import score_one
from .schema import parse_output, validate_target


def normalize_v2(target):
    """Normalize identifier display spelling in role/domain attributes only."""
    result = deepcopy(target)

    def visit(expr):
        if not isinstance(expr, dict):
            return
        for key in ('role', 'domain'):
            if isinstance(expr.get(key), str):
                expr[key] = ' '.join(expr[key].replace('_', ' ').casefold().split())
        for child in expr.get('args', []):
            visit(child)
        visit(expr.get('arg'))

    visit(result.get('expression'))
    return result


def score_v2(prediction, reference):
    """Keep invalid predictions invalid and retain all original scoring rules."""
    pred = parse_output(prediction) if isinstance(prediction, str) else prediction
    if not isinstance(pred, dict) or validate_target(pred) or validate_target(reference):
        return score_one(prediction, reference)
    return score_one(normalize_v2(pred), normalize_v2(reference))
