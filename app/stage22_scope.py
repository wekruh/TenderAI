"""Relational candidates over Stage 19 page text. All evidence is unreviewed."""
import json
from pathlib import Path
import re

_KEYS = ("document_id", "procedure_id", "lot_id", "version", "sha256")
_FIELDS = (
    ("buyer_name", "buyer", r"(?:buyer|contracting authority)(?: name)?"),
    ("supplier_name", "supplier", r"(?:successful supplier|contractor|awarded supplier)(?: name)?"),
    ("buyer_reference", "buyer", r"(?:buyer|contracting authority)(?:'s)? reference(?: number)?"),
    ("supplier_reference", "supplier", r"(?:supplier|bidder|contractor)(?:'s)? reference(?: number)?"),
    ("procurement_reference", "procurement", r"(?:procurement|procedure|internal) reference(?: number)?"),
    ("notice_identifier", "procurement", r"notice identifier"),
    ("contract_value", "procurement", r"(?:total value\s*\(estimated\)|estimated (?:total |contract |contract total )?value|contract value\s*\(estimated\))"),
    ("award_value", "procurement", r"(?:total value\s*\(awarded\)|awarded (?:contract )?value|contract value\s*\(awarded\)|value of (?:the )?contract)"),
    ("contract_dates", "procurement", r"contract dates\s*\(estimated\)"),
    ("enterprise_suitability", "procurement", r"(?:particular suitability|suitable for (?:small and medium.sized enterprises|smes|vcse\w*))"),
    ("category", "procurement", r"main procurement category"),
    ("procedure", "procurement", r"procedure type"),
    ("location", "procurement", r"contract locations?"),
    ("language", "procurement", r"(?:languages? that may be used for (?:the )?submission|submission languages?)"),
    ("enquiry_deadline", "procurement", r"(?:deadline for (?:submitting )?enquir(?:y|ies)|enquir(?:y|ies) deadline)"),
    ("submission_deadline", "procurement", r"tender submission deadline"),
    ("award_date", "procurement", r"award decision date\s*\(estimated\)"),
    ("electronic_submission", "procurement", r"tenders may be submitted electronically"),
    ("award_criteria", "procurement", r"award criteria"),
)
_LOT = re.compile(r"^\s*(?:lot(?:\s+(?:no\.?|number|id))?\s*[:#-]?\s*)(\d+|[A-Z]\d*)\b", re.I)
_WHOLE = re.compile(r"^(?:all lots|whole (?:contract|procurement|framework)|"
                    r"procurement (?:overall|summary)|overall (?:contract|framework))\b", re.I)
_SECTION = re.compile(r"^((?:\d+\.)+\d+|\d+\.)\s+(.{1,100})$")
_ELIG = re.compile(r"\b(?:supplier|tenderer|bidder|applicant|economic operator)\w*\b.*"
                   r"\b(?:must|shall|is required to|are required to)\b", re.I)
_STOP = re.compile(r"^(?:page\s+\d|possible extension|above the relevant threshold|"
                   r"particular suitability|participation|suppliers? to be|"
                   r".+ procedure description)\b", re.I)
_BAD = re.compile(r"\b(?:compare|versus|vs|hypothetical|example|not specified|"
                  r"actual|actually|final|confirmed|maximum|minimum price|budget)\b", re.I)


def _lot(value):
    if value is None:
        return None
    value = str(value).strip().casefold()
    value = re.sub(r"^lot\s*[:#-]?\s*", "", value)
    return str(int(value)) if value.isdigit() else value


def _lines(text):
    return [(m.group().strip(), m.start() + len(m.group()) - len(m.group().lstrip()),
             m.start() + len(m.group().rstrip()))
            for m in re.finditer(r"[^\r\n]+", text) if m.group().strip()]


def _label(line):
    head, sep, tail = line.partition(":")
    for field, role, pattern in _FIELDS:
        if re.fullmatch(pattern, head.strip(), re.I):
            return field, role, tail.strip() if sep else ""
    return None


def _intent(question):
    q = re.sub(r'"[^"]*"|“[^”]*”', " ", question).casefold()
    if _BAD.search(q):
        return None, None, None
    lots = {_lot(m.group(1)) for m in re.finditer(r"\blot\s+(\d+|[a-z]\d*)\b", q)}
    if len(lots) > 1:
        return None, None, None
    lot = next(iter(lots), None)
    if re.search(r"\b(?:successful|awarded) supplier\b|\bwho\b.*\bcontractor\b", q):
        field = "supplier_name"
    elif re.search(r"\b(?:buyer|contracting authority)\b", q) and re.search(r"\b(?:name|who)\b", q):
        field = "buyer_name"
    elif re.search(r"\b(?:supplier|bidder|contractor)\b.*\breference\b", q):
        field = "supplier_reference"
    elif re.search(r"\b(?:buyer|authority)\b.*\breference\b", q):
        field = "buyer_reference"
    elif re.search(r"\b(?:procurement|procedure|internal)\b.*\breference\b", q):
        field = "procurement_reference"
    elif re.search(r"\bnotice\b.*\b(?:identifier|number)\b", q):
        field = "notice_identifier"
    elif re.search(r"\b(?:enterprises?|smes?|vcses?)\b.*\b(?:suitab\w*|categor\w*)\b|"
                   r"\b(?:suitab\w*)\b.*\b(?:enterprises?|smes?|vcses?)\b", q):
        field = "enterprise_suitability"
    elif re.search(r"\b(?:enquir\w*|clarification\w*|questions)\b", q) and re.search(r"\b(?:deadline|when|due|by)\b", q):
        field = "enquiry_deadline"
    elif re.search(r"\b(?:tender|bid|submission)\w*\b", q) and re.search(r"\b(?:deadline|when|due|closing)\b", q):
        field = "submission_deadline"
    elif re.search(r"\baward\b.*\b(?:decision|date|when)\b|\bwhen\b.*\baward\b", q):
        field = "award_date"
    elif re.search(r"\baward\b.*\b(?:criteria|weight\w*)\b", q):
        field = "award_criteria"
    elif re.search(r"\b(?:value|amount|worth)\b", q):
        if re.search(r"\b(?:awarded|award)\b", q):
            field = "award_value"
        elif re.search(r"\b(?:estimated|estimate|anticipated|estimated value)\b", q):
            field = "contract_value"
        else:
            field = None
    elif re.search(r"\bcontract\b.*\b(?:dates?|start|end|period)\b", q):
        field = "contract_dates"
    elif re.search(r"\b(?:electronic\w*|online)\b", q) and re.search(r"\b(?:tender\w*|bid\w*|submit\w*|submission)\b", q):
        field = "electronic_submission"
    elif re.search(r"\blanguages?\b", q) and re.search(r"\b(?:bid\w*|tender\w*|submission|submit)\b", q):
        field = "language"
    elif re.search(r"\b(?:contract locations?|where.*contract)\b", q):
        field = "location"
    elif re.search(r"\bmain procurement category\b", q):
        field = "category"
    elif re.search(r"\b(?:procedure type|procurement procedure)\b", q):
        field = "procedure"
    elif re.search(r"\b(?:eligib\w*|minimum|qualification|must|shall)\b", q):
        field = "eligibility"
    else:
        field = None
    role = next((r for f, r, _ in _FIELDS if f == field), "supplier" if field == "eligibility" else None)
    return field, role, lot


class ScopeIndex:
    """Index only page records, retaining exact offsets and explicit transitions."""
    def __init__(self, records):
        pages = {}
        for item in records:
            if item.get("kind") != "page":
                continue
            if not all(k in item for k in _KEYS) or not all(item.get(k) for k in
                    ("document_id", "procedure_id", "version", "sha256")):
                continue
            key = tuple(item[k] for k in _KEYS)
            page = item.get("page")
            if type(page) is not int or page < 1 or not isinstance(item.get("text"), str):
                continue
            prior = pages.setdefault(key, {})
            if page in prior and prior[page] != item["text"]:
                raise ValueError("Conflicting page text")
            prior[page] = item["text"]
        self.candidates = []
        for key, group in pages.items():
            self._index(dict(zip(_KEYS, key)), group)

    @classmethod
    def from_records(cls, records):
        return cls(records)

    @classmethod
    def from_path(cls, path):
        with Path(path).open(encoding="utf8") as stream:
            return cls(json.loads(line) for line in stream)

    def _index(self, meta, pages):
        lines = []
        section, section_lot = "", _lot(meta["lot_id"])
        section_source = lot_source = None
        for page, text in sorted(pages.items()):
            for line, start, end in _lines(text):
                lot = _LOT.match(line)
                position = dict(page=page, start=start, end=end, quote=text[start:end])
                if lot:
                    section_lot, section = _lot(lot.group(1)), line
                    section_source = lot_source = position
                elif _WHOLE.match(line):
                    section_lot, section = None, line
                    section_source = lot_source = position
                elif _SECTION.match(line):
                    section = line
                    section_source = position
                lines.append(dict(line=line, page=page, start=start, end=end,
                                  section=section, section_lot=section_lot,
                                  section_source=section_source, lot_source=lot_source))
        def source(parts):
            out = []
            for part in parts:
                if out and out[-1]["page"] == part["page"]:
                    out[-1]["end"] = part["end"]
                    out[-1]["quote"] = pages[part["page"]][out[-1]["start"]:part["end"]]
                else:
                    out.append(dict(meta, page=part["page"], start=part["start"], end=part["end"],
                                    quote=pages[part["page"]][part["start"]:part["end"]],
                                    section=part["section"], section_lot=part["section_lot"],
                                    section_source=part["section_source"], lot_source=part["lot_source"]))
            return out
        for i, line in enumerate(lines):
            parsed = _label(line["line"])
            if parsed:
                field, role, value = parsed
                parts = [line]
                if not value:
                    values = []
                    for following in lines[i + 1:i + 5]:
                        if (following["page"] > parts[-1]["page"] + 1
                                or following["section_lot"] != line["section_lot"]
                                or following["section"] != line["section"]
                                or _label(following["line"]) or _STOP.match(following["line"])):
                            break
                        if values and not re.match(r"^(?:[£€$]\s*\d|(?:including|excluding) VAT\b|"
                                                   r"English$|Welsh$|French$|Irish$)", following["line"], re.I) and not (
                                field == "enterprise_suitability" and re.search(
                                    r"\b(?:SMEs?|VCSEs?|enterprises|organisations|organizations)\b",
                                    following["line"], re.I)):
                            break
                        if following["line"] == line["line"] or len(following["line"]) > 300:
                            break
                        values.append(following["line"])
                        parts.append(following)
                    value = "\n".join(values)
                if value:
                    self.candidates.append(dict(field=field, role=role, value=value,
                                                scope=dict(meta), sources=source(parts),
                                                section_lot=line["section_lot"]))
            elif _ELIG.search(line["line"]):
                self.candidates.append(dict(field="eligibility", role="supplier", value=line["line"],
                                            scope=dict(meta), sources=source([line]),
                                            section_lot=line["section_lot"]))

    def query(self, question, scope, *, cross_page=True):
        if not isinstance(scope, dict) or not all(k in scope for k in _KEYS):
            return {"candidates": [], "reason": "incomplete_scope"}
        field, role, explicit_lot = _intent(question)
        if not field:
            return {"candidates": [], "reason": "unsupported_or_ambiguous_intent"}
        target = _lot(scope["lot_id"])
        if explicit_lot is not None:
            if target is not None and target != explicit_lot:
                return {"candidates": [], "reason": "lot_conflict"}
            target = explicit_lot
        result = []
        for candidate in self.candidates:
            meta = candidate["scope"]
            if any(meta[k] != scope[k] for k in _KEYS if k != "lot_id"):
                continue
            if meta["lot_id"] is not None and _lot(meta["lot_id"]) != target:
                continue
            if candidate["section_lot"] != target or candidate["field"] != field or candidate["role"] != role:
                continue
            if not cross_page and len(candidate["sources"]) != 1:
                continue
            q = question.casefold()
            if field in ("contract_value", "award_value") and "vat" in q:
                required = [v for v in ("including vat", "excluding vat") if v in q]
                if not required or not all(v in candidate["value"].casefold() for v in required):
                    continue
            result.append(candidate)
        return {"candidates": result, "reason": "matched" if result else "no_scoped_field"}

    def accept(self, candidate, question, scope, *, cross_page=True):
        """Require exact indexed membership and all query constraints."""
        return candidate in self.query(question, scope, cross_page=cross_page)["candidates"]
