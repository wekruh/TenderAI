"""Experimental checks for source-bound Stage 22 candidates."""
import re

from app.stage17_answer import _fail

_SCOPE = ("document_id", "procedure_id", "lot_id", "version", "sha256")
_EXAMPLE = re.compile(r"\b(?:for example|for instance|illustrat\w*|hypothetical|"
                      r"worked example|bidder\s+[A-Z])\b|\be\.g\.", re.I)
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
    if not all(isinstance(s, dict) and type(s.get("page")) is int and s["page"] > 0
               and type(s.get("start")) is int and type(s.get("end")) is int
               and 0 <= s["start"] < s["end"] and isinstance(s.get("quote"), str)
               and len(s["quote"]) == s["end"] - s["start"] for s in sources):
        return False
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
    if field == "enterprise_suitability" and re.search(r"\b(?:two|2|both)\b", q):
        if not (re.search(r"\b(?:sme\w*|small and medium)\b", value, re.I)
                and re.search(r"\b(?:vcse\w*|voluntary|social enterprises)\b", value, re.I)):
            return False
    if field == "eligibility":
        stop = {"what", "which", "must", "shall", "should", "required", "requirement",
                "requirements", "applicant", "applicants", "supplier", "suppliers",
                "bidder", "bidders", "tenderer", "tenderers", "minimum", "eligibility",
                "qualifications", "have", "does", "their", "with", "that", "this", "from",
                "contract", "provide", "about", "under", "must", "shall"}
        terms = set(re.findall(r"[a-z]{4,}", q)) - stop
        evidence_terms = set(re.findall(r"[a-z]{4,}", value.casefold())) - stop
        if not terms.intersection(evidence_terms):
            return False
    if re.search(r"\b(?:unknown|not specified|not provided|as detailed|see (?:the )?tender documents)\b",
                 value, re.I):
        return False
    # A single field cannot answer independent requests for different fields.
    facets = [r"\b(?:value|amount|worth)\b", r"\b(?:dates?|start|finish)\b",
              r"\b(?:deadline|due|closing)\b", r"\b(?:criteria|weight\w*)\b",
              r"\b(?:suitab\w*|enterprises)\b"]
    if sum(bool(re.search(p, q)) for p in facets) > 1:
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
    if mode not in {"scope", "cross", "verify", "targeted"}:
        raise ValueError("Unknown verification mode")
    if not isinstance(scope, dict) or any(k not in scope for k in _SCOPE):
        return _fail("incomplete_scope")
    if mode == "targeted":
        reason = index.query(question, scope, cross_page=True).get("reason")
        if reason in {"unresolved_named_lot", "ambiguous_named_lot", "lot_conflict", "incomplete_scope"}:
            return _fail(reason)
    accepted = []
    rejected = []
    for candidate in candidates or []:
        if not isinstance(candidate, dict):
            continue
        if not index.accept(candidate, question, scope, cross_page=mode != "scope"):
            continue
        if mode in {"verify", "targeted"} and not _complete(question, candidate):
            rejected.append(candidate)
            continue
        accepted.append(candidate)
    if mode in {"verify", "targeted"} and accepted:
        # Conflicting values for the same requested field cannot be resolved by rank.
        groups = {(c.get("field"), c.get("role")) for c in accepted}
        if (mode == "targeted" and len(groups) == 1 and next(iter(groups))[0] == "eligibility"
                and len({_norm(c.get("value")) for c in accepted}) > 1):
            accepted = []
            groups = set()
        if not accepted:
            pass
        elif len(groups) != 1 or len({_norm(c.get("value")) for c in accepted}) != 1:
            return _fail("conflicting_candidates")
    if accepted:
        c = accepted[0]
        return {"answer": c["value"], "sources": c["sources"], "status": "answered",
                "route": "stage22_" + mode, "insufficient": False,
                "guard_reason": "source_bound_candidate",
                "uncertainty": "Unreviewed experimental extraction."}
    if mode != "verify" and isinstance(baseline, dict):
        if mode == "targeted":
            # A baseline remains unverified. Only explicit contradictions in its
            # own source justify suppressing an otherwise unrelated answer.
            answer = baseline.get("answer")
            sources = baseline.get("sources") or []
            excerpts = baseline.get("source_excerpts") or []
            if any(isinstance(s, dict) and any(k in s and s[k] != scope[k]
                   for k in _SCOPE) for s in sources):
                return _fail("inherited_scope_conflict")
            quotes = " ".join(str(s.get("quote") or s.get("text") or "")
                              for s in [*sources, *excerpts] if isinstance(s, dict))
            supplier_question = re.search(r"\b(?:who|which (?:supplier|company|organisation))\b.*"
                                          r"\b(?:awarded|won|successful|contractor)\b", question, re.I)
            buyer_quote = any(isinstance(s, dict) and re.match(
                r"\s*(?:buyer|contracting authority)(?: name)?\b", str(s.get("quote") or s.get("text") or ""), re.I)
                for s in [*sources, *excerpts])
            if (isinstance(answer, str) and answer.strip()
                    and ((_EXAMPLE.search(quotes) and not _EXAMPLE.search(question))
                         or (_ACTUAL.search(question) and re.search(r"\bestimated\b", quotes, re.I))
                         or (supplier_question and buyer_quote))):
                return _fail("inherited_role_conflict")
        return dict(baseline, inherited_unverified=True,
                    uncertainty="Inherited cached answer. Independent review required.")
    if mode == "verify" and not _TARGET.search(question) and not _UNSAFE_INHERIT.search(question):
        # Outside the typed domain, retain the original result with its original
        # provenance. Its content remains unverified and cannot establish support.
        if isinstance(baseline, dict):
            answer = baseline.get("answer")
            sources = baseline.get("sources") or []
            excerpts = baseline.get("source_excerpts") or []
            bind = getattr(index, "bind_source", None)
            scoped = bool(sources) and callable(bind) and all(bind(s, scope) for s in sources)
            quote = " ".join(str(s.get("quote") or "") for s in sources if isinstance(s, dict))
            if (scoped and isinstance(answer, str) and _norm(answer) in _norm(quote)
                    and answer.strip() and answer.strip().casefold() != "insufficient evidence"
                    and baseline.get("status") != "abstain" and not baseline.get("insufficient")):
                return dict(baseline, inherited_unverified=True,
                            uncertainty="Inherited cached answer. Independent review required.")
    return _fail("no_verified_candidate")
