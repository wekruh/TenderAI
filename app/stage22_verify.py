"""Experimental checks for source-bound Stage 22 candidates."""
import re

from app.stage17_answer import _fail

_SCOPE = ("document_id", "procedure_id", "lot_id", "version", "sha256")
_EXAMPLE = re.compile(r"\b(?:for example|for instance|e\.g\.|illustrat\w*|hypothetical|"
                      r"example|bidder\s+[A-Z])\b", re.I)
_ACTUAL = re.compile(r"\b(?:actual(?:ly)?|ultimately|won|winner|awarded|paid|final)\b", re.I)
_CONDITION = re.compile(r"\b(?:subject to|provided|if|unless|where|notify|notifying|"
                        r"confirmation|conditional|condition|upon)\b", re.I)
_TARGET = re.compile(
    r"\b(?:values?|amount|worth|cost|price|rates?|dates?|deadlines?|"
    r"enquir\w*|clarification\w*|submission|submit\w*|electronic\w*|"
    r"categor\w*|procedure|locations?|languages?|identifier|reference|"
    r"award\w*|criteri\w*|weight\w*|suitab\w*|eligib\w*|minimum|maximum|"
    r"qualif\w*|turnover|supplier|bidder|applicant)\b", re.I)
_UNSAFE_INHERIT = re.compile(r"\b(?:actual(?:ly)?|ultimately|won|winner|paid|"
                             r"final|not|never|unless|hypothetical)\b", re.I)


def _norm(value):
    return " ".join(str(value or "").casefold().split())


def _complete(question, candidate):
    """Reject known role and completeness failures using explicit source language."""
    q = _norm(question)
    field = candidate.get("field")
    value = candidate.get("value")
    sources = candidate.get("sources") or []
    if not isinstance(value, str) or not value.strip() or not sources:
        return False
    text = " ".join(str(s.get("quote") or "") for s in sources if isinstance(s, dict))
    if _norm(value) not in _norm(text):
        return False
    if _EXAMPLE.search(text) and not _EXAMPLE.search(q):
        return False
    if _ACTUAL.search(q):
        # The word "award" in award criteria is a separate concept.
        if field not in {"award_value", "award_date", "supplier_name"}:
            return False
        if re.search(r"\b(?:who|which organi[sz]ation)\b", q) and field != "supplier_name":
            return False
        if re.search(r"\bpaid\b", q):
            return False
        if re.search(r"\b(?:estimated|anticipated|proposed)\b", text, re.I):
            return False
    if re.search(r"\b(?:weight\w*|percentage|percent)\b", q) and not re.search(
            r"\d\s*%", value):
        return False
    if re.search(r"\b(?:maximum|max|cap|ceiling)\b", q) and not re.search(
            r"\b(?:maximum|max|cap|ceiling|up to|not exceed)\b", text, re.I):
        return False
    if re.search(r"\b(?:minimum|min|at least|threshold)\b", q) and not re.search(
            r"\b(?:minimum|min|at least|threshold|no less than)\b", text, re.I):
        return False
    if "excluding" in q and "including" in q and "vat" in q:
        if not all(re.search(r"\b" + x + r"\s+VAT\b", value, re.I)
                   for x in ("excluding", "including")):
            return False
    if re.search(r"\b(?:start|begin)\b", q) and re.search(r"\b(?:end|finish)\b", q):
        if field != "contract_dates" or not re.search(r"\bto\b|\band\b|[–—]", value, re.I):
            return False
    if re.search(r"\b(?:conditions?|subject to|under what circumstances)\b", q):
        if not _CONDITION.search(value):
            return False
    return True


def verify(question, baseline, candidates, scope, index, *, mode="verify"):
    """Select source-bound candidates. Scope/cross are ablations of full verification.

    The caller obtains candidates from the same index with cross_page disabled
    for scope mode. Inherited answers remain explicitly unverified.
    """
    if mode not in {"scope", "cross", "verify"}:
        raise ValueError("Unknown verification mode")
    if not isinstance(scope, dict) or any(k not in scope for k in _SCOPE):
        return _fail("incomplete_scope")
    accepted = []
    for candidate in candidates or []:
        if not isinstance(candidate, dict):
            continue
        if not index.accept(candidate, question, scope, cross_page=mode != "scope"):
            continue
        if mode == "verify" and not _complete(question, candidate):
            continue
        accepted.append(candidate)
    if mode == "verify" and accepted:
        # Conflicting values for the same requested field cannot be resolved by rank.
        groups = {(c.get("field"), c.get("role")) for c in accepted}
        if len(groups) != 1 or len({_norm(c.get("value")) for c in accepted}) != 1:
            return _fail("conflicting_candidates")
    if accepted:
        c = accepted[0]
        return {"answer": c["value"], "sources": c["sources"], "status": "answered",
                "route": "stage22_" + mode, "insufficient": False,
                "guard_reason": "source_bound_candidate",
                "uncertainty": "Unreviewed experimental extraction."}
    if mode != "verify" and isinstance(baseline, dict):
        return dict(baseline, inherited_unverified=True,
                    uncertainty="Inherited cached answer. Independent review required.")
    if mode == "verify" and not _TARGET.search(question) and not _UNSAFE_INHERIT.search(question):
        # Outside the typed domain, retain the original result with its original
        # provenance. Its content remains unverified and cannot establish support.
        if isinstance(baseline, dict):
            answer = baseline.get("answer")
            sources = baseline.get("sources") or []
            excerpts = baseline.get("source_excerpts") or []
            scoped = all(isinstance(s, dict) and all(
                k not in s or s[k] == scope[k] for k in _SCOPE) for s in sources)
            if (scoped and (sources or excerpts) and isinstance(answer, str)
                    and answer.strip() and answer.strip().casefold() != "insufficient evidence"
                    and baseline.get("status") != "abstain" and not baseline.get("insufficient")):
                return dict(baseline, inherited_unverified=True,
                            uncertainty="Inherited cached answer. Independent review required.")
    return _fail("no_verified_candidate")
