"""Experimental document-index grounded answering with conservative C+ fallback."""
import json

from app.stage7_context import bind_context
from app.stage9_solver import solve
from scripts.stage5_run import COMMON, FORMATS
from scripts.stage6_replay import parse_variant


def answer_question(question, evidence, baseline, model):
    """Evidence is retrieved KB records scoped by the caller to one document."""
    evidence = [dict(item, id=f"E{i}") for i, item in enumerate(evidence, 1)]
    def fallback(reason):
        # Preserve the original C+ result and its provenance without inventing support.
        if isinstance(baseline, dict):
            return dict(baseline, route="cplus", fallback_reason=reason)
        return {"answer": "", "sources": [], "status": "abstain", "route": "none",
                "fallback_reason": reason}

    if not evidence:
        return fallback("no_evidence")
    scopes = {(e.get("document_id"), e.get("procedure_id"), e.get("lot_id"), e.get("version"))
              for e in evidence}
    if len(scopes) != 1:
        return fallback("mixed_scope")
    tables = [e for e in evidence if e.get("kind") == "table"]
    if tables:
        result = solve(question, tables)
        if result.get("status") == "answered":
            return {"route": "table", "status": "answered", "sources": [result["source"]],
                    "answer": "; ".join(f"{k}: {v}" for k, v in result["values"].items()),
                    "uncertainty": result["source"].get("uncertainty")}
    payload = [{"id": e["id"], "text": e["text"], "heading": e.get("heading"),
                "before": e.get("previous_text"), "after": e.get("next_text"),
                "page": e.get("page")} for e in evidence]
    raw = model.chat([{"role": "system", "content": COMMON + FORMATS["B"]},
                      {"role": "user", "content": json.dumps(
                          {"question": question, "evidence": payload}, ensure_ascii=False)}],
                     adapter=False, max_new_tokens=420)
    answer, requested = parse_variant(raw, "B")
    bound = bind_context(answer, evidence, requested, question)
    if not bound["accepted"]:
        return fallback(bound["reason"])
    return {"route": "kb", "status": "answered", "answer": bound["answer"],
            "sources": bound["sources"], "uncertainty": bound["uncertainty"]}
