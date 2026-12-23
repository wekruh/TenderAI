"""Scoped, schema-first answers over a prebuilt Stage 19 index."""
import re

from app.stage17_answer import _fail, _value, _DATE, _UNSAFE, _POLAR
from app.stage17_intent import _SPECS, _clean, _compatible, _descriptor, _safe, rule_route
from app.stage19_index import iter_index

_KEYS = ("document_id", "procedure_id", "lot_id", "version")
_DEFAULT = object()


def _norm(text):
    return " ".join(str(text or "").casefold().split())


def answer(question, index_path, scope, cached=None, intent=_DEFAULT, *, records=None):
    """Read only the specified source scope. Cached answers are explicitly inherited.

    An explicit null intent abstains. Omit intent to use the deterministic router.
    """
    if not isinstance(scope, dict) or not scope.get("document_id") or not scope.get("procedure_id"):
        return _fail("unknown_scope")
    if not all(k in scope for k in _KEYS):
        return _fail("incomplete_scope")
    q = _clean(question)
    if not _safe(q):
        return _fail("unsupported_qualifier")
    literal = rule_route(question)
    if intent is None:
        return _fail("unknown_intent")
    descriptor = literal if intent is _DEFAULT else intent
    if descriptor is not None:
        if not isinstance(descriptor, dict) or descriptor.get("intent") not in _SPECS:
            return _fail("invalid_intent")
        name = descriptor["intent"]
        roles = {
            "award_decision": r"\baward\b.*\b(?:decision|date)\b|\bdecision\b.*\baward\b",
            "enquiry_deadline": r"\b(?:enquir\w*|clarification\w*|questions)\b",
            "submission_deadline": r"\b(?:tender\w*|bids?|submission|submit)\b",
            "contract_dates": r"\bcontract\b.*\b(?:dates?|start|end|finish|begin)\b|"
                              r"\b(?:start|end|finish|begin)\b.*\bcontract\b",
        }
        if name in roles and not re.search(roles[name], q):
            return _fail("incompatible_role")
        if (not _compatible(name, q) or (literal and literal["intent"] != name)
                or (name == "award_page" and not re.search(r"\bpages?\b", q))
                or (name == "contract_dates" and re.search(r"\bduration\b|\bhow long\b", q))):
            return _fail("incompatible_intent")
        # Never trust a caller-provided regex or endpoint.
        descriptor = _descriptor(name, q)
        label = descriptor["label"]
        if name == "electronic_submission":
            if not re.search(r"\b(?:are|is)\b.*\belectronic\b.*\b(?:permitted|allowed|accepted)\b", q):
                return _fail("unsupported_electronic_intent")
            label = r"tenders may be submitted electronically"
        if name == "submission_deadline" and re.search(r"\b(?:enquir\w*|clarification\w*|participat\w*)\b", q):
            return _fail("ambiguous_deadline_role")
    else:
        name, label = None, None

    candidates, pages, found, invalid = [], {}, False, False
    items = records if records is not None else iter_index(
        index_path, document_id=scope["document_id"], procedure_id=scope["procedure_id"],
        lot_id=scope["lot_id"], version=scope["version"])
    for item in items:
        if any(item.get(k) != scope[k] for k in _KEYS):
            continue
        page = item.get("page")
        if type(page) is not int or page < 1:
            continue
        if item.get("kind") == "page":
            page_text = _norm(item.get("text"))
            if page in pages and pages[page] != page_text:
                return _fail("conflicting_pages")
            pages[page] = page_text
        if not label or item.get("kind") not in {"field", "heading"}:
            continue
        field = str(item.get("label") or "").rstrip(":").strip()
        if not re.fullmatch(label, field, re.I):
            continue
        found = True
        quote = item.get("quote") or ""
        if not quote or _norm(field) not in _norm(quote) or _norm(quote) not in pages.get(page, ""):
            invalid = True
            continue
        source = {k: scope[k] for k in _KEYS}
        source.update(page=page, quote=quote)
        if name == "award_page":
            candidates.append((f"Award criteria are listed on page {page}.", source))
            continue
        value = item.get("value")
        if not isinstance(value, str) or not value.strip() or _norm(value) not in _norm(quote):
            invalid = True
            continue
        lines = [v.strip() for v in value.splitlines() if v.strip()]
        result = _value(name, field, lines, question)
        if not result:
            invalid = True
            continue
        extracted, _ = result
        if descriptor.get("endpoint"):
            dates = _DATE.findall(lines[0])
            if len(dates) != 2:
                continue
            extracted = dates[0 if descriptor["endpoint"] == "start" else 1]
        candidates.append((extracted, source))
    if invalid:
        return _fail("invalid_field")
    if candidates:
        if len({_norm(v) for v, _ in candidates}) != 1:
            return _fail("conflicting_values")
        value, source = candidates[0]
        return {"answer": value, "sources": [source], "status": "answered", "route": "schema",
                "insufficient": False, "guard_reason": "scoped_typed_field",
                "uncertainty": "Unreviewed source extraction."}
    if found:
        return _fail("invalid_field")
    # Missing-field fallback stays unverified and must cite the same indexed page.
    if (not isinstance(cached, dict) or cached.get("insufficient") or cached.get("status") == "abstain"
            or _UNSAFE.search(question) or _POLAR.search(question)
            or re.search(r"\b(?:not|never|unless|bank|account|iban|swift)\b", question, re.I)):
        return _fail("missing_field")
    text = cached.get("answer")
    sources = cached.get("sources") or []
    if (not isinstance(text, str) or not text.strip() or not sources or _UNSAFE.search(text)
            or re.match(r"\s*(?:yes|no)\b", text, re.I)):
        return _fail("missing_field")
    for source in sources:
        if not isinstance(source, dict) or any(source.get(k) != scope[k] for k in _KEYS):
            return _fail("cached_scope")
        quote = _norm(source.get("quote"))
        if not quote or quote not in pages.get(source.get("page"), ""):
            return _fail("cached_quote")
    return dict(cached, inherited_unverified=True,
                uncertainty="Inherited cached answer. Independent review required.")
