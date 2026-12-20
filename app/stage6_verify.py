"""Experimental evidence binding. Lexical checks cannot establish entailment."""
import re


def _norm(text):
    return " ".join(str(text or "").split())


def _numbers(text):
    return set(re.findall(r"\b\d+(?:[.,]\d+)*\b", text))


def _terms(text):
    stop = set("the a an is are was were be been of to in on for and or by with what which how must shall it its as at from this that does do".split())
    return set(re.findall(r"[a-z]{3,}", text.lower())) - stop


_UNITS = (
    r"\b(?:months?|years?|days?|weeks?|hours?)\b",
    r"\b(?:EUR|USD|GBP|euros?|dollars?|pounds?)\b|[€$£]",
    r"%|\bpercent(?:age)?\b",
)


def _units(text):
    result = set()
    for pattern in _UNITS:
        for token in re.findall(pattern, text, re.I):
            token = token.lower()
            token = {"€": "eur", "euro": "eur", "euros": "eur", "$": "usd",
                     "dollar": "usd", "dollars": "usd", "£": "gbp",
                     "pound": "gbp", "pounds": "gbp", "percent": "%", "percentage": "%"}.get(token, token)
            if token in {"months", "years", "days", "weeks", "hours"}:
                token = token[:-1]
            result.add(token)
    return result


def verify_answer(answer, evidence, requested_id=None, question=""):
    """Bind a candidate to retrieved evidence. Unknown scope never authorizes fallback.

    Each evidence item has id, text, document_id and page. Optional scope fields
    are procedure_id, lot_id, version. Caller should supply scoped retrieval.
    """
    def reject(reason):
        return {"accepted": False, "reason": reason, "answer": "", "sources": []}

    if not isinstance(answer, str) or not answer.strip():
        return reject("empty_answer")
    answer = _norm(answer)
    answer = re.sub(r"\s*\[E\d+\]\s*$", "", answer).strip()
    if not answer or re.search(r"\b(?:insufficient evidence|cannot be determined|not enough information)\b", answer, re.I):
        return reject("insufficient")
    valid = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        page = item.get("page")
        if (not item.get("id") or not item.get("document_id") or type(page) is not int
                or page < 1 or not _norm(item.get("text"))):
            continue
        valid.append(item)
    requested = str(requested_id or "").strip().strip("[]")
    chosen = [item for item in valid if str(item["id"]).strip("[]") == requested]
    if len(chosen) > 1:
        return reject("ambiguous_id")
    if chosen:
        scope = chosen[0]
    else:
        # Fallback requires a unique known procedure, lot and version context.
        scopes = {(i.get("procedure_id"), i.get("lot_id"), i.get("version")) for i in valid}
        if len(scopes) != 1 or not next(iter(scopes), (None,))[0]:
            return reject("unknown_scope")
        scope = valid[0]
    keys = ("procedure_id", "lot_id", "version")
    candidates = [i for i in valid if i["document_id"] == scope["document_id"]
                  and all(i.get(k) == scope.get(k) for k in keys)]
    # Compare individual spans. A whole page can contain unrelated values.
    spans = []
    for item in candidates:
        text = _norm(item["text"])
        for span in re.split(r"(?<=[.!?;])\s+(?=[A-Z])|\n+", text):
            if len(span) >= 12:
                spans.append((item, span))
    nums, units = _numbers(answer), _units(answer)
    terms = _terms(answer) | (_terms(question) if question else set())
    matches = []
    for item, span in spans:
        if not nums <= _numbers(span) or not units <= _units(span):
            continue
        negation = r"\b(?:not|never|no|without|cannot)\b"
        if bool(re.search(negation, answer, re.I)) != bool(re.search(negation, span, re.I)):
            continue
        overlap = len(terms & _terms(span))
        if overlap < 2:
            continue
        matches.append((overlap, item, span))
    if not matches:
        return reject("no_support")
    # Preserve the model's cited evidence when it passes the same checks.
    # Prefer the surrounding source text for context, including short spans.
    matches.sort(key=lambda m: (str(m[1]["id"]).strip("[]") != requested, -m[0], len(m[2])))
    _, item, span = matches[0]
    return {"accepted": True, "reason": "lexical_support_review_required",
            "answer": answer, "sources": [{"id": item["id"], "document_id": item["document_id"],
            "page": item["page"], "quote": span, "context": _norm(item["text"]),
            **{k: item.get(k) for k in keys}}],
            "uncertainty": "Semantic entailment and omitted conditions require review."}
