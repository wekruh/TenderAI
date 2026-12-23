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
_ABSENT = re.compile(r"\b(?:unknown|unspecified|not (?:specified|provided|available|stated|applicable)|"
                     r"n/a|none|tbc|to be confirmed)\b|https?://|\.pdf\b|^page\s+\d|"
                     r"^this is a published notice|^find a tender|^copyright", re.I)
_MONEY = re.compile(r"(?:[£€$]\s*\d[\d,.]*|\d[\d,.]*\s*(?:GBP|EUR|USD)\b)", re.I)
_DATE = re.compile(r"\b(?:\d{1,2}\s+(?:January|February|March|April|May|June|July|August|"
                   r"September|October|November|December)\s+\d{4}|\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4})\b", re.I)
_VAT_PAIR = re.compile(r"\b(excluding|including)\s+and\s+(excluding|including)\s+vat\b", re.I)


def _valid_value(field, value):
    """Reject orphan headings, footers and absent values before indexing."""
    if not value or len(value) > 600 or _ABSENT.search(value):
        return False
    if field in ("contract_value", "award_value"):
        return bool(_MONEY.match(value.strip()))
    if field in ("contract_dates", "enquiry_deadline", "submission_deadline", "award_date"):
        return bool(_DATE.match(value.strip()))
    if field == "electronic_submission":
        return bool(re.fullmatch(r"yes|no|allowed|not allowed|permitted|not permitted", value, re.I))
    if field == "category":
        return bool(re.fullmatch(r"goods|services|works", value, re.I))
    if field == "procedure":
        return bool(re.search(r"\b(?:open|restricted|competitive|negotiated|direct|selective)\b.*\bprocedure\b", value, re.I))
    if field == "enterprise_suitability":
        return bool(re.search(r"\b(?:SMEs?|VCSEs?|enterprises?|organisations?|organizations?)\b", value, re.I))
    if field == "language":
        return bool(re.search(r"\b(?:English|Welsh|Irish|French|German|Spanish|Italian|Dutch|Portuguese)\b", value, re.I))
    if field == "award_criteria":
        return bool(re.search(r"\d+(?:\.\d+)?\s*%", value))
    if field.endswith("_reference") or field == "notice_identifier":
        return bool(re.search(r"\d|[A-Z]{2,}[-/]", value))
    return bool(re.search(r"[a-zA-Z]{3}", value)) and not bool(_label(value))


def _lot(value):
    if value is None:
        return None
    value = str(value).strip().casefold()
    value = re.sub(r"^lot\s*[:#-]?\s*", "", value)
    return str(int(value)) if value.isdigit() else value


def _title(value):
    return " ".join(str(value).strip(" \"'“”‘’:-").casefold().split())


def _named_lot(question):
    """Return None for no named lot, empty for an unresolvable lot reference."""
    if not re.search(r"\blot\b", question, re.I):
        return None
    if re.search(r"\blot\s+(?:\d+|[A-Z]\d*)\b", question, re.I):
        return None
    match = re.search(r"\b(?:for|of|in|under)\s+(?:the\s+)?([^?.,;:]+?)\s+lot\b",
                      question, re.I)
    if not match:
        match = re.search(r"[“\"]([^”\"]+)[”\"]\s+lot\b", question, re.I)
    return _title(match.group(1)) if match else ""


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
    if (re.search(r"\b(?:buyer|authority)\b.*\b(?:and|or)\b.*\b(?:supplier|bidder|contractor)\b", q)
            or re.search(r"\b(?:supplier|bidder|contractor)\b.*\b(?:and|or)\b.*\b(?:buyer|authority)\b", q)
            or re.search(r"\b(?:enquir\w*|clarification\w*)\b.*\b(?:and|or)\b.*\b(?:tender\w*|bid\w*)\b", q)
            or re.search(r"\b(?:value|values|amount)\b.*\b(?:and|or)\b.*\b(?:date|deadline|location|reference)\b", q)):
        return None, None, None
    if re.search(r"\b(?:and|or)\b", q) and re.search(
            r"\b(?:procedure type|main procurement category|contract locations?|notice identifier)\b"
            r".*\b(?:and|or)\b.*\b(?:reference|deadline|dates?|value|location|category|procedure)\b", q):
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
    elif re.search(r"\b(?:values?|amount|worth)\b", q):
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
        self.pages = pages
        self.lot_titles = {}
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
        titles = self.lot_titles.setdefault(tuple(meta[k] for k in _KEYS), {})
        for i, line in enumerate(lines):
            match = _LOT.match(line["line"])
            if not match:
                continue
            suffix = _title(line["line"][match.end():].lstrip(" .:–—-"))
            title = suffix
            if not title and i + 2 < len(lines) and lines[i + 1]["line"].casefold().rstrip(":") == "title":
                nxt = lines[i + 2]
                if nxt["section_lot"] == line["section_lot"] and not _LOT.match(nxt["line"]):
                    title = _title(nxt["line"])
            if title and len(title) <= 120:
                titles.setdefault(title, set()).add(line["section_lot"])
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
                values = [value] if value else []
                for following in lines[i + 1:i + 7]:
                    text = following["line"]
                    header = re.fullmatch(r"Page\s+(\d+)\s+to\s+(\d+)", text, re.I)
                    if (header and field in ("contract_value", "award_value") and values
                            and following["page"] == parts[-1]["page"] + 1
                            and int(header.group(1)) == following["page"]
                            and int(header.group(2)) >= following["page"]):
                        # A printed page header is not evidence. Join only a
                        # complementary VAT amount immediately after it.
                        pos = lines.index(following)
                        if pos + 1 >= len(lines):
                            break
                        nxt = lines[pos + 1]
                        old = " ".join(values).casefold()
                        new = nxt["line"].casefold()
                        pair = (("excluding vat" in old and "including vat" in new)
                                or ("including vat" in old and "excluding vat" in new))
                        if (nxt["page"] == following["page"] and nxt["section"] == line["section"]
                                and nxt["section_lot"] == line["section_lot"]
                                and _MONEY.match(nxt["line"]) and pair):
                            continue
                        break
                    if (following["page"] > parts[-1]["page"] + 1
                            or following["section_lot"] != line["section_lot"]
                            or following["section"] != line["section"]
                            or _label(text) or _STOP.match(text) or _ABSENT.search(text)
                            or len(text) > 300):
                        break
                    if not values:
                        if field == "award_criteria" and re.search(r"\b(?:weight|weighting|description)\b", text, re.I):
                            parts.append(following)
                            continue
                        if not _valid_value(field, text):
                            break
                    else:
                        continuation = (
                            field in ("contract_value", "award_value") and bool(_MONEY.search(text))
                            and bool(re.search(r"\b(?:including|excluding) VAT\b", text, re.I))
                            or field == "enterprise_suitability" and bool(re.search(
                                r"\b(?:SMEs?|VCSEs?|enterprises|organisations|organizations)\b", text, re.I))
                            or field == "language" and _valid_value(field, text)
                            or field == "award_criteria" and _valid_value(field, text))
                        if not continuation:
                            break
                    values.append(text)
                    parts.append(following)
                value = "\n".join(values)
                if _valid_value(field, value):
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
        named = _named_lot(question)
        if named is not None:
            matching = set()
            for key, titles in self.lot_titles.items():
                meta = dict(zip(_KEYS, key))
                if all(meta[k] == scope[k] for k in _KEYS if k != "lot_id"):
                    matching.update(titles.get(named, set()))
            if not matching:
                return {"candidates": [], "reason": "unresolved_named_lot"}
            if len(matching) != 1:
                return {"candidates": [], "reason": "ambiguous_named_lot"}
            named_id = next(iter(matching))
            if target is not None and target != named_id:
                return {"candidates": [], "reason": "lot_conflict"}
            target = named_id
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
                if _VAT_PAIR.search(q):
                    required = ["including vat", "excluding vat"]
                if not required or not all(v in candidate["value"].casefold() for v in required):
                    continue
            if field == "eligibility":
                stop = {"what", "which", "must", "shall", "supplier", "suppliers", "tenderer",
                        "bidder", "minimum", "eligibility", "eligible", "qualification", "required",
                        "requirements", "requirement", "contract", "tender", "provide", "have", "that"}
                words = {w for w in re.findall(r"[a-z]{4,}", q) if w not in stop}
                if not words.intersection(re.findall(r"[a-z]{4,}", candidate["value"].casefold())):
                    continue
            if field == "enterprise_suitability" and re.search(
                    r"\b(?:two|2|both|categories|enterprises)\b", q):
                v = candidate["value"].casefold()
                sme = bool(re.search(r"\bsmes?\b|small and medium.sized", v))
                vcse = bool(re.search(r"\bvcses?\b|voluntary|community|social enterprise", v))
                if not (sme and vcse):
                    continue
            result.append(candidate)
        return {"candidates": result, "reason": "matched" if result else "no_scoped_field"}

    def accept(self, candidate, question, scope, *, cross_page=True):
        """Require exact indexed membership and all query constraints."""
        return candidate in self.query(question, scope, cross_page=cross_page)["candidates"]

    def bind_source(self, source, scope):
        """Verify a source is an exact slice of the specified indexed scope."""
        if not isinstance(source, dict) or not isinstance(scope, dict):
            return False
        if not all(k in scope and source.get(k) == scope[k] for k in _KEYS):
            return False
        key = tuple(scope[k] for k in _KEYS)
        page, start, end = (source.get(k) for k in ("page", "start", "end"))
        if any(type(v) is not int for v in (page, start, end)):
            return False
        text = self.pages.get(key, {}).get(page)
        return (isinstance(text, str) and 0 <= start < end <= len(text)
                and source.get("quote") == text[start:end])
