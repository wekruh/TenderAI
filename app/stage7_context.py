"""Experimental context binding for cited QA. Evidence remains untrusted."""
from app.stage6_verify import verify_answer


_SCOPE = ("procedure_id", "lot_id", "version")


def bind_context(answer, evidence, requested_id=None, question=""):
    """Bind only the cited ID. Preserve source text and optional surrounding context.

    Lexical checks are a screening signal, not semantic verification.
    """
    def reject(reason):
        return {"accepted": False, "reason": reason, "answer": "", "sources": [],
                "uncertainty": "Source support requires review."}

    requested = str(requested_id or "").strip().strip("[]")
    if not requested:
        return reject("missing_id")
    matches = [e for e in evidence if isinstance(e, dict)
               and str(e.get("id", "")).strip("[]") == requested]
    if len(matches) != 1:
        return reject("missing_or_ambiguous_id")
    item = matches[0]
    result = verify_answer(answer, [item], requested, question)
    if not result["accepted"]:
        return reject(result["reason"])
    source = result["sources"][0]
    # Preserve original text exactly. Never join adjacent records from other scopes.
    source["context"] = item["text"]
    source["context_parts"] = []
    for key in ("heading", "before", "after"):
        value = item.get(key)
        if isinstance(value, str) and value:
            source["context_parts"].append({"kind": key, "text": value})
    extra = item.get("context_text")
    if isinstance(extra, str) and extra:
        same_scope = all(item.get("context_" + k) == item.get(k)
                         for k in ("document_id",) + _SCOPE)
        same_page = item.get("context_page") == item.get("page")
        if same_scope and same_page:
            source["context_parts"].append({"kind": "context_text", "text": extra})
    result["reason"] = "cited_context_review_required"
    result["uncertainty"] = "Lexical screening cannot verify entailment or omitted conditions."
    return result
