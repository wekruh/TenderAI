"""CPU field extraction with explicit scope, typed checks and bounded retrieval retry."""
import re

from app.stage16_evidence import scoped_evidence
from app.stage17_intent import route, rule_route


_DATE = re.compile(
    r"\b\d{1,2}(?:st|nd|rd|th)?\s+(?:January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+\d{4}\b", re.I)
_TIME = re.compile(r"\b(?:\d{1,2}:\d{2}(?:\s*(?:am|pm))?|\d{1,2}\s*(?:am|pm))\b", re.I)
_MONEY = re.compile(r"£\s*\d[\d,]*(?:\.\d{1,2})?")
_SCOPE = ("document_id", "procedure_id", "lot_id", "version", "page")
_STOP = re.compile(
    r"^(?:page\s+\d|award |contract (?:dates|locations?|value|period)|total value|"
    r"main procurement|procedure |deadline|enquiry |tender |notice |submission|"
    r"languages? |suppliers? |description|possible extension|above the|cpv |"
    r"reference|documents|participation|particular suitability|where |how )", re.I)


def _fail(reason):
    return {"answer": "", "sources": [], "status": "abstain", "route": "abstain",
            "insufficient": True, "guard_reason": reason,
            "uncertainty": "Unreviewed experimental extraction."}


def _value(intent, label, lines, question):
    """Return only values whose type and local label agree."""
    q = question.lower()
    first = lines[0] if lines else ""
    if not first:
        return None
    if re.search(r"electronic|electronically", label, re.I):
        if first.lower() not in ("yes", "no") or re.search(r"\b(?:not|never|unless)\b", q):
            return None
        return ("Yes, electronic tenders are permitted." if first.lower() == "yes"
                else "No, electronic tenders are not permitted."), 1
    if "value" in label.lower() and "estimated" in label.lower():
        values = []
        for line in lines[:2]:
            m = re.fullmatch(r"(£\s*\d[\d,]*(?:\.\d{1,2})?)\s+(excluding|including)\s+VAT", line, re.I)
            if not m:
                break
            values.append((m.group(2).lower(), line))
        if not values or len({k for k, _ in values}) != len(values):
            return None
        if "vat" in q and not {"including", "excluding"} <= {k for k, _ in values}:
            return None
        return " ".join(v for _, v in values), len(values)
    if re.search(r"date|deadline", label, re.I):
        dates = _DATE.findall(first)
        if not dates:
            return None
        if "contract dates" in label.lower():
            if len(dates) != 2 or not re.search(r"\bto\b", first, re.I):
                return None
            if "start date" in q and "end" not in q:
                return dates[0], 1
            if "end date" in q and "start" not in q:
                return dates[1], 1
        elif len(dates) != 1:
            return None
        return first, 1
    if "language" in label.lower():
        # A language name per line; stop at the next heading.
        vals = []
        for line in lines:
            if not re.fullmatch(r"[A-Za-z][A-Za-z -]{1,35}", line):
                break
            vals.append(line)
        return (" ".join(vals), len(vals)) if vals else None
    if intent == "category":
        return (first, 1) if first.lower() in {"goods", "services", "works"} else None
    if intent == "procedure":
        return (first, 1) if re.fullmatch(
            r"(?:open|restricted|competitive flexible|competitive|negotiated|selective|direct) procedure",
            first, re.I) else None
    if intent == "notice_identifier":
        return (first, 1) if re.fullmatch(r"\d{4}/[A-Z]\s+\d{3}-\d+", first, re.I) else None
    if intent == "reference":
        return (first, 1) if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_/-]{2,70}", first) else None
    if intent != "contract_location":
        return None
    if len(first) > 140 or re.search(r"https?://|\.pdf\b|\b(?:unknown|not specified)\b", first, re.I):
        return None
    return first, 1


def answer(question, evidence, prepared, mode="retry"):
    """Rules use the fixed router, semantic uses the local router, retry adds scoped hits."""
    if mode not in {"rules", "semantic", "retry"}:
        raise ValueError("Unknown mode")
    if re.search(r"\b(?:actual(?:ly)?|final|ultimately|confirmed|not|never|unless)\b", question, re.I):
        return _fail("unsupported_qualifier")
    intent = rule_route(question) if mode == "rules" else route(question, method="semantic")
    if not intent:
        return _fail("unknown_intent")
    # Start with KB records only. Retry may add hits only within the KB scope.
    items = scoped_evidence(question, evidence, prepared if mode == "retry" else {})
    if not items:
        return _fail("unknown_scope")
    label_pattern = intent.get("label")
    if intent.get("intent") == "electronic_submission":
        # A method or portal is a different question from permission.
        if not re.search(r"\b(?:are|is)\b.*\belectronic\b.*\b(?:permitted|allowed|accepted)\b",
                         question, re.I):
            return _fail("unsupported_electronic_intent")
        label_pattern = r"tenders may be submitted electronically"
    if intent.get("intent") == "submission_deadline":
        if re.search(r"\b(?:enquir\w*|clarification\w*|participat\w*)\b", question, re.I):
            return _fail("ambiguous_deadline_role")
    if not label_pattern:
        return _fail("unknown_label")
    candidates = []
    for item in items:
        text = item["text"]
        spans = [m for m in re.finditer(r"[^\r\n]+", text) if m.group().strip()]
        lines = [m.group().strip() for m in spans]
        for i, line in enumerate(lines):
            # Identifiers are sometimes printed on the same line as their label.
            inline = re.fullmatch(r"(" + label_pattern + r"):\s*(.+)", line, re.I)
            if inline and intent.get("intent") in {"notice_identifier", "reference"}:
                result = _value(intent.get("intent"), inline.group(1), [inline.group(2)], question)
                if result:
                    source = {k: item.get(k) for k in _SCOPE}
                    source.update(quote=line, context=text)
                    candidates.append((result[0], source))
                continue
            if not re.fullmatch(label_pattern, line.rstrip(":"), re.I):
                continue
            if intent.get("intent") == "award_page":
                source = {k: item.get(k) for k in _SCOPE}
                source.update(quote=line, context=text)
                candidates.append((f"Award criteria are listed on page {item['page']}.", source))
                continue
            vals = []
            for following in lines[i + 1:i + 4]:
                if _STOP.match(following):
                    break
                vals.append(following)
            result = _value(intent.get("intent"), line, vals, question)
            if not result:
                continue
            value, count = result
            if intent.get("endpoint") and "contract dates" in line.lower():
                dates = _DATE.findall(vals[0])
                if len(dates) != 2:
                    continue
                value = dates[0 if intent["endpoint"] == "start" else 1]
            quote = text[spans[i].start():spans[i + count].end()]
            source = {k: item.get(k) for k in _SCOPE}
            source.update(quote=quote, context=text)
            candidates.append((value, source))
    if not candidates:
        return _fail("no_typed_field")
    if len({" ".join(v.lower().split()) for v, _ in candidates}) != 1:
        return _fail("conflicting_values")
    value, source = candidates[0]
    return {"answer": value, "sources": [source], "status": "answered", "route": mode,
            "insufficient": False, "guard_reason": "typed_field",
            "uncertainty": "Unreviewed experimental extraction."}


_TYPED_DOMAIN = re.compile(
    r"\b(?:dates?|deadlines?|due|submitted|submission|submit|electronic\w*|"
    r"VAT|values?|cost|price|money|amount|category|procedure|locations?|"
    r"languages?|identifier|reference|award|enquir\w*|clarification\w*)\b", re.I)
_UNSAFE = re.compile(
    r"\b(?:bank|banking|account|iban|swift|payment|accounting|"
    r"organisation number|organization number|actual|final|confirmed|"
    r"not|never|unless|except|without|unknown|insufficient)\b", re.I)
_POLAR = re.compile(r"^\s*(?:is|are|was|were|do|does|did|can|could|will|would|should|has|have)\b", re.I)


def hybrid(question, evidence, prepared, baseline, mode="retry"):
    """Prefer typed evidence. Inherit only out-of-domain, source-bound text.

    Inherited text remains unverified. This policy deliberately excludes typed
    domains even when the router abstains or a typed field conflicts.
    """
    result = answer(question, evidence, prepared, mode)
    if result.get("status") == "answered":
        return result
    if (_TYPED_DOMAIN.search(question) or _UNSAFE.search(question)
            or _POLAR.search(question) or re.search(
                r"\b(?:and|or|all|both|list|documents|requirements|criteria|options|conditions)\b",
                question, re.I)):
        return result
    if not isinstance(baseline, dict) or baseline.get("status") == "abstain" or baseline.get("insufficient"):
        return result
    text = baseline.get("answer")
    sources = baseline.get("sources") or []
    if not isinstance(text, str) or not text.strip() or not sources or _UNSAFE.search(text):
        return result
    if re.match(r"\s*(?:yes|no)\b", text, re.I):
        return result
    items = scoped_evidence(question, evidence, prepared)
    keys = ("document_id", "procedure_id", "lot_id", "version", "page")
    norm = lambda s: " ".join(str(s or "").casefold().split())
    for source in sources:
        if not isinstance(source, dict) or not source.get("quote"):
            return result
        quote = norm(source["quote"])
        if not any(all(source.get(k) == item.get(k) for k in keys)
                   and quote in norm(item.get("text")) for item in items):
            return result
    # Require the inherited answer itself to occur within a cited quote.
    if not any(norm(text).rstrip(".") in norm(s["quote"]) for s in sources):
        return result
    return dict(baseline, inherited_unverified=True,
                uncertainty="Inherited unverified answer. Independent review required.")
