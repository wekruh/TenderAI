"""Conservative experimental checks for source-grounded answers."""
import re


_FIELDS = (
    (r"\bcontract location", r"contract locations?"),
    (r"\bprocedure type\b", r"procedure type"),
    (r"\benquir(?:y|ies)\b.*\bdeadline\b|\bdeadline\b.*\benquir(?:y|ies)\b",
     r"deadline for (?:submitting )?enquir(?:y|ies)|enquiry deadline"),
    (r"\bestimated contract (?:start|end|dates)|\bestimated contract start and end dates\b",
     r"contract dates\s*\(estimated\)"),
    (r"\bestimated total contract value\b", r"total value\s*\(estimated\)"),
    (r"\btender submission deadline\b", r"tender submission deadline"),
    (r"\b(?:on which|what) page\b.*\baward criteria\b", r"award criteria"),
)


def _field_candidate(question, evidence):
    """Read explicitly labelled fields from one scoped source only."""
    q = question.lower()
    patterns = [label for intent, label in _FIELDS if re.search(intent, q)]
    if len(patterns) != 1 or not evidence:
        return None
    candidates = []
    for item in evidence:
        if not isinstance(item, dict):
            continue
        lines = [line.strip() for line in item.get("text", "").splitlines() if line.strip()]
        for i, line in enumerate(lines):
            if not re.fullmatch(patterns[0], line.rstrip(":"), re.I):
                continue
            if "which page" in q or "what page" in q:
                page = item.get("page")
                if isinstance(page, int) and page > 0:
                    candidates.append((f"Award criteria are listed on page {page}.", item, line))
                continue
            values = []
            for following in lines[i+1:i+4]:
                if re.search(r"^(?:page \d|below the|contract dates|main procurement|cpv |"
                             r"contract locations?|procedure type|deadline|total value|"
                             r"contract period|award criteria|tender |notice |"
                             r"enquiry deadline|procurement|submission)", following, re.I):
                    break
                values.append(following)
            if not values:
                continue
            value = " ".join(values)
            if len(value) > 350 or re.search(r"https?://|\.pdf\b|\b(?:not specified|unknown)\b", value, re.I):
                continue
            if "vat" in q and not ("including vat" in value.lower() and "excluding vat" in value.lower()):
                continue
            if "start" in q and "end" in q and not re.search(r"\bto\b|\d.*\d", value, re.I):
                continue
            candidates.append((value, item, line + "\n" + "\n".join(values)))
    # Multiple distinct values or scopes require review.
    if not candidates:
        return None
    scopes = {(x[1].get("document_id"), x[1].get("procedure_id"),
               x[1].get("lot_id"), x[1].get("version")) for x in candidates}
    if len(scopes) != 1 or len({x[0].lower() for x in candidates}) != 1:
        return None
    value, item, quote = candidates[0]
    source = {k: item.get(k) for k in ("document_id", "procedure_id", "lot_id", "version", "page")}
    source["quote"] = quote
    return value, source


def refine(question, result, evidence=None):
    """Retain provenance for accepted answers; abstain on explicit mismatches."""
    if not isinstance(result, dict):
        return result
    answer = result.get("answer", "") or ""
    if not answer or result.get("status") == "abstain" or result.get("insufficient"):
        candidate = _field_candidate(question, evidence)
        if candidate:
            value, source = candidate
            return dict(result, answer=value, sources=[source], status="answered",
                        route="field", insufficient=False, guard_reason="explicit_field",
                        uncertainty="Unreviewed extracted field.")
        return result
    if result.get("route") == "cplus":
        return result
    # For an explicitly labelled, unambiguous field, retain the complete
    # source value instead of a shortened model paraphrase.
    candidate = _field_candidate(question, evidence)
    if candidate:
        value, source = candidate
        meaningful = set(re.findall(r"[a-z]{4,}|\d+", answer.lower()))
        field_tokens = set(re.findall(r"[a-z]{4,}|\d+", value.lower()))
        if meaningful & field_tokens and source.get("document_id") and source.get("page"):
            return dict(result, answer=value, sources=[source], route="field",
                        status="answered", guard_reason="explicit_field",
                        uncertainty="Unreviewed extracted field.")
    q = question.lower()
    a = answer.lower()
    sources = result.get("sources") or []
    context = "\n".join(str(s.get("context") or s.get("quote") or "")
                        for s in sources if isinstance(s, dict)).lower()

    def reject(reason):
        return dict(result, answer="", sources=[], status="abstain",
                    route="abstain", guard_reason=reason)

    if re.search(r"\.pdf\b", a):
        return reject("filename_as_answer")
    if "on which page" in q or "what page" in q:
        # A page reference must match the actual source, not a page range in its text.
        pages = [s.get("page") for s in sources if isinstance(s, dict)]
        if not pages or not any(str(p).isdigit() for p in pages):
            return reject("missing_page")
    if re.search(r"\b(actual|actually|final|ultimately)\b", q) and re.search(
            r"\b(estimated|estimate|proposed|planned|closest)\b", a):
        return reject("estimate_for_actual")
    if "deadline" in q and not re.search(r"\b(deadline|by|before|closing|submission|submit)\b", a):
        return reject("deadline_not_identified")
    if "procedure type" in q and not re.search(r"\b(open|selective|restricted|competitive|negotiated|competition|direct)\b", a):
        return reject("procedure_not_identified")
    # Check the local qualifier surrounding each money amount when VAT is requested.
    if "vat" in q and re.search(r"\b(including|excluding) vat\b", a):
        amounts = re.findall(r"£[\d,]+(?:\.\d+)?", a)
        for amount in amounts:
            for match in re.finditer(re.escape(amount), a):
                tail = a[match.end():match.end()+20]
                qualifier = re.match(r"\s*(including|excluding) vat", tail)
                if qualifier and not re.search(re.escape(amount) + r"\s*" + qualifier.group(1) + r" vat", context):
                    return reject("vat_amount_mismatch")
    return result
