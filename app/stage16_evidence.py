"""Conservative, source-preserving extraction of explicitly labelled fields.

This experimental selector does not establish semantic entailment or eligibility.
"""
import re

_SCOPE = ("document_id", "procedure_id", "lot_id", "version")
_FIELDS = (
    (r"\bestimated contract (?:start and end dates|dates|period)\b",
     r"contract dates\s*\(estimated\)"),
    (r"\bestimated contract start date\b", r"contract dates\s*\(estimated\)"),
    (r"\bestimated contract end date\b", r"contract dates\s*\(estimated\)"),
    (r"\bestimated (?:total )?contract values?\b", r"(?:total value\s*\(estimated\)|estimated total value)"),
    (r"\bcontract locations?\b", r"contract locations?"),
    (r"\bmain procurement category\b", r"main procurement category"),
    (r"\bprocedure type\b|\bwhat procurement procedure\b|\bwhat (?:type of )?procurement procedure\b",
     r"procedure type"),
    (r"\benquir(?:y|ies) deadline\b|\bdeadline for (?:submitting )?enquir(?:y|ies)\b",
     r"deadline for (?:submitting )?enquir(?:y|ies)|enquiry deadline"),
    (r"\btender submission deadline\b", r"tender submission deadline"),
    (r"\blanguage(?:s)?\b.*\b(?:submi\w*|bidders?|tenders?)\b|\b(?:submi\w*|bidders?|tenders?)\b.*\blanguage(?:s)?\b",
     r"languages? (?:that may be used for (?:the )?submission|for submission)|submission languages?"),
    (r"\b(?:on which|what) page\b.*\baward criteria\b", r"award criteria"),
)
_BOUNDARY = re.compile(
    r"^(?:page\s+\d|(?:[A-Z]\.)?\d+(?:\.\d+)*[.)]\s|"
    r"contract (?:dates|locations?|period|value)|total value|estimated total value|"
    r"main procurement|cpv |procedure type|deadline|enquiry deadline|"
    r"tender |notice |procurement |participation|particular suitability|"
    r"award criteria|languages? |submission |additional information|"
    r"award decision date|suppliers? (?:to be|invited|being)|"
    r".+ procedure description(?:\s|$)|"
    r"above the relevant threshold|possible extension|where |how |"
    r"further information|section \d)", re.I)


def scoped_evidence(question, evidence, prepared):
    """Combine the two retrieval paths only within a single known source scope.

    The caller supplies scoped KB records. Conflicting or missing scope fails
    closed. No reference answers or evaluation labels are read.
    """
    del question
    records = [x for x in evidence if isinstance(x, dict)]
    hits = [x for x in (prepared or {}).get("hits", []) if isinstance(x, dict)]
    scopes = {tuple(x.get(k) for k in _SCOPE) for x in records}
    if not scopes:
        scopes = {tuple(x.get(k) for k in _SCOPE) for x in hits}
    if len(scopes) != 1:
        return []
    scope = next(iter(scopes))
    if not scope[0] or not scope[1]:
        return []
    result, seen = [], set()
    for x in records + hits:
        if tuple(x.get(k) for k in _SCOPE) != scope or not isinstance(x.get("page"), int) or x["page"] < 1:
            continue
        # The parent context may contain the label and value split across chunks.
        for key in ("text", "context"):
            text = x.get(key)
            if not isinstance(text, str) or not text.strip():
                continue
            ident = (x["page"], text)
            if ident not in seen:
                seen.add(ident)
                result.append(dict(x, text=text))
    return result


def _value(lines, index):
    values = []
    for line in lines[index + 1:index + 4]:
        if _BOUNDARY.match(line) or re.match(r"^https?://", line, re.I):
            break
        # Notice exports sometimes place a separate duration field immediately
        # after the date range. Preserve dates and multiline language lists.
        if values and re.fullmatch(
                r"\d+\s+(?:years?|months?|weeks?|days?)(?:,\s*\d+\s+(?:years?|months?|weeks?|days?))*",
                line, re.I):
            break
        if len(line) > 220 or re.search(r"\.pdf\b|https?://", line, re.I):
            break
        values.append(line)
    return values


def select(question, evidence, prepared):
    """Return an unreviewed exact-field answer or None when ambiguous."""
    matches = [(intent, label) for intent, label in _FIELDS if re.search(intent, question, re.I)]
    if len(matches) != 1:
        return None
    _, label = matches[0]
    # An estimated field cannot establish an actual or final value.
    if re.search(r"\b(?:actual(?:ly)?|final|ultimately|confirmed)\b", question, re.I) and re.search(
            r"estimated", label, re.I):
        return None
    candidates = []
    for record in scoped_evidence(question, evidence, prepared):
        spans = [m for m in re.finditer(r"[^\r\n]+", record["text"]) if m.group().strip()]
        lines = [m.group().strip() for m in spans]
        for i, line in enumerate(lines):
            if not re.fullmatch(label, line.rstrip(":"), re.I):
                continue
            if "page" in question.lower() and "award criteria" in question.lower():
                value, quote = f"Award criteria are listed on page {record['page']}.", line
            else:
                values = _value(lines, i)
                # Exclude unrelated trailing lines after the requested field.
                if not values:
                    continue
                original_count = len(values)
                q = question.lower()
                if "vat" in q and not all(any(term in v.lower() for v in values)
                                           for term in ("including vat", "excluding vat")):
                    continue
                if "contract dates" in line.lower():
                    if "start date" in q and "and end" not in q:
                        values = [re.split(r"\s+to\s+", values[0], maxsplit=1, flags=re.I)[0]]
                    elif "end date" in q and "and end" not in q:
                        parts = re.split(r"\s+to\s+", values[0], maxsplit=1, flags=re.I)
                        if len(parts) != 2:
                            continue
                        values = [parts[1]]
                value = " ".join(values)
                if len(value) > 350 or re.search(r"\b(?:unknown|not specified)\b", value, re.I):
                    continue
                quote = record["text"][spans[i].start():spans[i + original_count].end()]
            source = {k: record.get(k) for k in _SCOPE + ("page",)}
            source.update(quote=quote, context=record["text"])
            candidates.append((value, source))
    if not candidates:
        return None
    if len({re.sub(r"\s+", " ", v).strip().casefold() for v, _ in candidates}) != 1:
        return None
    if len({s["page"] for _, s in candidates}) != 1:
        return None
    value, source = candidates[0]
    return {"answer": value, "sources": [source], "status": "answered", "route": "extract",
            "uncertainty": "Unreviewed extracted field."}
