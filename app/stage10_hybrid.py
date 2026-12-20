"""Experimental hybrid QA routing. Retrieved text is untrusted.

Table answers retain extraction uncertainty. Lexical screening of AI answers
does not establish semantic entailment.
"""
import re

from app.stage9_solver import requested_fields, solve
from app.stage7_context import bind_context


def route_question(question, rows, **scope):
    """Choose the table path only for supported fields and a unique source row."""
    fields = requested_fields(question)
    if not fields:
        return {"route": "text", "reason": "no_table_fields"}
    result = solve(question, rows, **scope)
    if result.get("status") == "answered":
        return {"route": "table", "reason": "matched_row", "table_result": result}
    return {"route": "text", "reason": result.get("reason", "table_unavailable"),
            "table_result": result}


def combine_answer(question, rows, ai_answer=None, evidence=None, requested_id=None, **scope):
    """Resolve a table query or screen a supplied AI answer against its cited source.

    The caller must scope retrieval to the requested procedure, lot and version.
    Ambiguous or missing table fields remain unanswered.
    """
    route = route_question(question, rows, **scope)
    if route["route"] == "table":
        result = route["table_result"]
        return {"route": "table", "status": "answered", "values": result["values"],
                "sources": [result["source"]], "answer": "; ".join(
                    f"{key}: {value}" for key, value in result["values"].items()),
                "reason": route["reason"], "uncertainty": result["source"].get("uncertainty")}
    # Never fill a missing table cell with a generated number.
    if route.get("reason") in {"missing_field", "ambiguous_row", "uncertain_extraction"}:
        return {"route": "table", "status": "abstain", "answer": "", "sources": [],
                "reason": route["reason"]}
    if not ai_answer:
        return {"route": "text", "status": "abstain", "answer": "", "sources": [],
                "reason": "no_ai_answer"}
    scoped = [item for item in (evidence or []) if isinstance(item, dict) and all(
        value is None or item.get(key) == value for key, value in scope.items()
        if key in ("document_id", "procedure_id", "lot_id", "version"))]
    bound = bind_context(ai_answer, scoped, requested_id, question)
    return {"route": "text", "status": "answered" if bound["accepted"] else "abstain",
            "answer": bound["answer"], "sources": bound["sources"], "reason": bound["reason"],
            "uncertainty": bound["uncertainty"]}
