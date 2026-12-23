"""Conservative CPU-only verification of experimental answers.

Only canonical field selections and narrowly extractive sentences are accepted.
All results remain unreviewed. Retrieval and scope selection are separate steps.
"""
import re

from app.stage16_evidence import scoped_evidence, select


def _norm(value):
    return " ".join(str(value or "").casefold().split()).rstrip(" .")


def _identity(item):
    return tuple(item.get(k) for k in ("document_id", "procedure_id", "lot_id", "version", "page"))


def _abstain(answer, reason):
    return dict(answer, answer="", sources=[], status="abstain", route="abstain",
                insufficient=True, guard_reason=reason)


def _bound_sources(sources, items):
    bound = []
    for source in sources or []:
        if not isinstance(source, dict) or not _norm(source.get("quote")):
            return []
        matches = [item for item in items if _identity(item) == _identity(source)
                   and _norm(source["quote"]) in _norm(item.get("text"))]
        if not matches:
            return []
        bound.append(dict(source))
    return bound


def verify(question: str, answer: dict, evidence: list, prepared: dict) -> dict:
    """Verify or repair citations using scoped evidence. Never rewrite a claim."""
    if not isinstance(answer, dict):
        return _abstain({}, "invalid_answer")
    text = answer.get("answer") or ""
    if not isinstance(text, str) or not _norm(text) or answer.get("status") == "abstain" or answer.get("insufficient"):
        return _abstain(answer, "insufficient")
    if re.search(r"\b(?:actual(?:ly)?|final|ultimately|confirmed)\b", question, re.I) and re.search(
            r"\b(?:estimated|estimate|planned|proposed)\b", text, re.I):
        return _abstain(answer, "estimate_for_actual")
    items = scoped_evidence(question, evidence, prepared)
    if not items:
        return _abstain(answer, "unknown_scope")
    canonical = select(question, evidence, prepared)
    if canonical and _norm(canonical.get("answer")) == _norm(text):
        sources = _bound_sources(canonical.get("sources"), items)
        if sources:
            return dict(answer, sources=sources, status="answered", insufficient=False,
                        guard_reason="canonical_field", uncertainty="Unreviewed extracted field.")
    # Exact sentences are accepted only for simple questions. Avoid yes/no
    # transformations and multi-part questions, which need explicit binding.
    if re.search(r"^\s*(?:is|are|was|were|do|does|did|can|could|will|would|should|has|have)\b|"
                 r"\b(?:and|or|both|including|excluding|list|all)\b", question, re.I):
        return _abstain(answer, "unverified_polarity_or_completeness")
    if re.match(r"\s*(?:yes|no)\b", text, re.I):
        return _abstain(answer, "unverified_polarity")
    stop = set("what which when where how the a an is are was were of to in for on does do".split())
    terms = set(re.findall(r"[a-z]{3,}", question.lower())) - stop
    matches = []
    for item in items:
        if not item.get("document_id") or type(item.get("page")) is not int or item["page"] < 1:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", item.get("text", "")):
            if _norm(sentence) != _norm(text):
                continue
            if len(terms & set(re.findall(r"[a-z]{3,}", sentence.lower()))) < 2:
                continue
            source = {k: item.get(k) for k in ("document_id", "procedure_id", "lot_id", "version", "page")}
            source["quote"] = sentence.strip()
            matches.append(source)
    if not matches:
        return _abstain(answer, "no_verified_field_or_sentence")
    return dict(answer, sources=[matches[0]], status="answered", insufficient=False,
                guard_reason="extractive_sentence", uncertainty="Unreviewed extracted sentence.")
