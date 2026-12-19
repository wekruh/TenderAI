"""Sequential, label-free V10 QA evaluation helpers.

The caller owns model loading, GPU authorization, isolated retrieval and local
output files. References are deliberately not an input to inference.
"""

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import re
import time

from app.grounded_qa import generate_combined_answer
from core.generation import answer, experimental_grounded, experimental_fallback
from core.generation.experimental_verify import generate_b, verify_b


def file_sha256(path):
    digest = sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_questions(questions, excluded_procedures=()):
    """Reject duplicate IDs, overlapping procedures and changed source files."""
    ids = set()
    excluded = set(excluded_procedures)
    for q in questions:
        if q["id"] in ids or q["procedure"] in excluded:
            raise ValueError("Duplicate ID or excluded procedure: " + q["id"])
        ids.add(q["id"])
        if file_sha256(q["file"]) != q["sha256"]:
            raise ValueError("Source hash mismatch: " + q["id"])
    return ids


def assert_disjoint(holdout, other):
    """Enforce procedure and source isolation, including alternate ID punctuation."""
    def procedure(value):
        return re.sub(r"[^a-z0-9]", "", value.casefold())

    procedures = {procedure(q["procedure"]) for q in other}
    sources = {q["sha256"] for q in other}
    if any(procedure(q["procedure"]) in procedures or q["sha256"] in sources for q in holdout):
        raise ValueError("Holdout overlaps another split by procedure or source hash")


@contextmanager
def source_names(names):
    """Set source names for the sequential experiment, restoring them on exit."""
    modules = (answer, experimental_grounded, experimental_fallback)
    previous = [module.document_names for module in modules]
    try:
        for module in modules:
            module.document_names = lambda: names
        yield
    finally:
        for module, original in zip(modules, previous):
            module.document_names = original


def _record(result):
    fields = ("answer", "raw", "valid_citations", "unsupported", "insufficient",
              "answer_mode", "source_excerpts", "uncertainty")
    record = {field: result.get(field) for field in fields}
    if record["raw"] is None:
        record["raw"] = result.get("raw_answer")
    return record


def _check_cached(cached, question, hits):
    if cached["id"] != question["id"]:
        raise ValueError("Cached baseline ID mismatch")
    if cached.get("retrieved") is not None:
        actual = [{"document_id": h["document_id"], "page": int(h["page"])} for h in hits]
        if cached["retrieved"] != actual:
            raise ValueError("Cached baseline retrieval changed: " + question["id"])
    elif cached.get("retrieved_pages") != [int(h["page"]) for h in hits]:
        raise ValueError("Legacy baseline page order changed: " + question["id"])


def evaluate_case(question, hits, base_model, tuned_view, base_view, names,
                  cached_c_plus=None, include_base_direct=False):
    """Compare actual C+ with tuned direct draft plus its verification.

    base_model is the underlying NF4 model. Its chat and selector explicitly
    disable the adapter. Views route chat to the requested adapter state.
    """
    if any(h["document_id"] != question["sha256"] for h in hits):
        raise ValueError("Retrieval escaped the selected source: " + question["id"])
    started = time.monotonic()
    if cached_c_plus is None:
        baseline = _record(generate_combined_answer(base_model, question["question"], hits))
        baseline_origin = "live_c_plus"
    else:
        _check_cached(cached_c_plus, question, hits)
        baseline = _record(cached_c_plus)
        baseline_origin = ("cached_document_and_page" if cached_c_plus.get("retrieved") is not None
                           else "cached_legacy_page_order")
    draft = generate_b(tuned_view, question["question"], hits, names=names)
    tuned = verify_b(tuned_view, question["question"], hits, draft, names=names)
    result = {"id": question["id"], "C_plus": baseline, "C_plus_origin": baseline_origin,
              "V10": _record(tuned), "V10_draft": _record(draft),
              "retrieved": [{"document_id": h["document_id"], "page": int(h["page"])}
                            for h in hits],
              "elapsed_seconds": round(time.monotonic() - started, 3)}
    if include_base_direct:
        base_draft = generate_b(base_view, question["question"], hits, names=names)
        result["base_direct"] = _record(verify_b(
            base_view, question["question"], hits, base_draft, names=names))
    return result


def iter_evaluation(questions, retrieve, base_model, tuned_view, base_view,
                    cached_baselines=None, include_base_direct=False):
    """Yield records sequentially; retrieve receives a question-only manifest row."""
    validate_questions(questions)
    names = {q["sha256"]: q["document"] for q in questions}
    with source_names(names):
        for q in questions:
            hits = retrieve(q)[:5]
            cached = None if cached_baselines is None else cached_baselines[q["id"]]
            yield evaluate_case(q, hits, base_model, tuned_view, base_view, names,
                                cached, include_base_direct)


def summarize_grades(grades, expected_ids):
    """Summarize explicitly assigned source grades without inferring correctness."""
    ids = [row["id"] for row in grades]
    if len(ids) != len(set(ids)) or set(ids) != set(expected_ids):
        raise ValueError("Grade IDs do not exactly match the frozen evaluation IDs")
    allowed = {"complete", "partial", "wrong", "abstain"}
    if any(row["grade"] not in allowed or not row.get("reason") for row in grades):
        raise ValueError("Every grade needs a valid outcome and source-based reason")
    return {grade: sum(row["grade"] == grade for row in grades) for grade in sorted(allowed)}


def retrieval_page_hits(outputs, references):
    """Post-inference physical-page Hit@5, matching source hash and page."""
    refs = {ref["id"]: ref for ref in references}
    ids = [row["id"] for row in outputs]
    if len(refs) != len(references) or len(ids) != len(set(ids)) or set(ids) != set(refs):
        raise ValueError("Retrieval and reference IDs must match exactly")
    return {row["id"]: any(hit["document_id"] == refs[row["id"]]["source_sha256"]
                           and int(hit["page"]) == refs[row["id"]]["page"]
                           for hit in row["retrieved"][:5]) for row in outputs}


def phase4_gate(tuned_grades, baseline_grades, expected_ids, page_hits):
    """Apply the agreed strict gates to supplied source grades and page hits."""
    ids = set(expected_ids)
    if len(ids) != 30 or set(page_hits) != ids or any(type(v) is not bool for v in page_hits.values()):
        raise ValueError("Exactly 30 paired cases and page-hit decisions required")
    tuned = summarize_grades(tuned_grades, ids)
    baseline = summarize_grades(baseline_grades, ids)
    hits = sum(page_hits.values())
    delta = tuned["complete"] - baseline["complete"]
    checks = {"complete_at_least_23": tuned["complete"] >= 23,
              "wrong_at_most_1": tuned["wrong"] <= 1,
              "abstain_at_most_4": tuned["abstain"] <= 4,
              "hit_at_5_at_least_29": hits >= 29,
              "complete_improvement_at_least_3": delta >= 3}
    return {"tuned": tuned, "baseline": baseline, "hit_at_5": hits,
            "complete_delta": delta, "checks": checks, "passed": all(checks.values())}
