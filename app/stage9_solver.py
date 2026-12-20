"""Conservative, source-linked queries over extracted table rows."""
import re

STOP = set("what how many much are is the a an for at of in on and to from listed list "
           "does do be by with should are entered amounts amount quantity quantities frequency "
           "frequencies cost costs price prices annual per visit unit times number much often "
           "seasonal specified required table listed full carry out additional".split())
FIELDS = {
    "quantity": r"\b(?:quantity|quantities|how many|number of)\b",
    "frequency": r"\b(?:frequency|frequencies|how often|seasonal)\b",
    "price": r"\b(?:price|prices|cost|costs|fee|fees|rate|rates|charge|charges)\b",
}


def terms(text):
    words = re.findall(r"[a-z]+|\d+", (text or "").lower())
    return {re.sub(r"(?:ing|s)$", "", w) if len(w) > 4 else w
            for w in words if w not in STOP}


def requested_fields(question):
    fields = [name for name, pattern in FIELDS.items() if re.search(pattern, question, re.I)]
    if "price" in fields:
        if re.search(r"\bannual\b", question, re.I) and re.search(r"\bper visit\b", question, re.I):
            return ["price_per_visit", "annual_price"]
        if re.search(r"\bannual\b", question, re.I):
            return ["annual_price"]
        if re.search(r"\bper visit\b", question, re.I):
            return ["price_per_visit"]
    return fields


def solve(question, rows, document_id=None, procedure_id=None, lot_id=None, version=None):
    """Return structured values only for an unambiguous matching source row."""
    fields = requested_fields(question)
    query = terms(question)
    if not fields or not query:
        return {"status": "abstain", "reason": "unsupported_question"}
    candidates = []
    for row in rows:
        if any(expected is not None and row.get(key) != expected for key, expected in
               (("document_id", document_id), ("procedure_id", procedure_id),
                ("lot_id", lot_id), ("version", version))):
            continue
        description = terms(row.get("description") or "")
        if not description:
            continue
        context = terms(" ".join(str(row.get(k) or "") for k in ("heading", "text")))
        overlap = query & description
        if not overlap:
            continue
        score = (len(overlap) + len(query & terms(row.get("heading") or "")),
                 len(overlap), len(query & context))
        candidates.append((score, row))
    if not candidates:
        return {"status": "abstain", "reason": "no_matching_row"}
    candidates.sort(key=lambda item: item[0], reverse=True)
    best_score, row = candidates[0]
    if len(candidates) > 1 and candidates[1][0] == best_score:
        return {"status": "abstain", "reason": "ambiguous_row"}
    uncertainty = row.get("uncertainty") or []
    if any(item not in ("approximate_column_alignment", "ambiguous_price",
                        "possible_wrapped_rows") for item in uncertainty):
        return {"status": "abstain", "reason": "uncertain_extraction"}
    def value_for(field):
        value = row.get(field)
        if value is not None:
            return value
        if field in ("price_per_visit", "annual_price"):
            matches = []
            for header, cell in zip(row.get("headers", []), row.get("cells", [])):
                label = (header or "").lower()
                if field == "price_per_visit" and "per visit" in label:
                    matches.append(cell)
                if field == "annual_price" and ("annual" in label or "p.a." in label):
                    matches.append(cell)
            if len(matches) == 1:
                return matches[0]
        return None
    values = {field: value_for(field) for field in fields}
    if any(value is None or str(value).strip() == "" for value in values.values()):
        return {"status": "abstain", "reason": "missing_field", "values": values}
    return {"status": "answered", "values": values,
            "source": {key: row.get(key) for key in
                       ("document_id", "procedure_id", "lot_id", "version", "page",
                        "text", "heading", "uncertainty")}}
