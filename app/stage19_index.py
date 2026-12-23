"""Streaming, question-independent PDF candidate index.

All records are unreviewed. PDF layout positions are approximate. Text offsets
refer to the extracted page text, never to PDF byte offsets.
"""
import hashlib
import json
from pathlib import Path
import re

_HEADING = re.compile(r"^(?:(\d+(?:\.\d+)*[.)]|\d+(?:\.\d+)+)\s+\S.{0,100}|[A-Z][A-Z /&-]{4,90})$")
_LABEL = re.compile(
    r"\b(?:dates?|deadlines?|values?|locations?|category|procedure type|identifiers?|references?|"
    r"languages?|submission|criteria|weights?|duration|period|methods?|frequency|prices?|"
    r"costs?|quantity|amounts?|payment|electronic(?:ally)?|scope|description)\b", re.I)
_ELIG = re.compile(r"\b(?:must|shall|required|eligible|eligibility|minimum|unless|"
                   r"qualification|exclusion|evidence of|criteria)\b", re.I)
_WEIGHT = re.compile(r"\b\d+(?:\.\d+)?\s*%")
_CELL = re.compile(r"\S+(?: {1,2}\S+)*")


def _digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _lines(text):
    return [(m.group().strip(), m.start() + len(m.group()) - len(m.group().lstrip()),
             m.end() - len(m.group()) + len(m.group().rstrip()))
            for m in re.finditer(r"[^\r\n]+", text) if m.group().strip()]


def _text_boxes(page):
    """Collect enclosing text-run boxes when simple PDF font metrics permit.

    Complex fonts and missing metrics yield no box. Coordinates are in PDF
    user space and describe the whole run, not a character-level rectangle.
    """
    boxes = []
    def visit(text, cm, tm, font, size):
        run = text.strip()
        if not run or not run.isascii() or "\n" in run or not font or not size:
            return
        try:
            font = font.get_object()
            if str(font.get("/Subtype")) not in ("/Type1", "/TrueType"):
                return
            encoding = font.get("/Encoding")
            if encoding and str(encoding) not in ("/WinAnsiEncoding", "/MacRomanEncoding"):
                return
            widths = font["/Widths"]
            first = int(font["/FirstChar"])
            descriptor = font["/FontDescriptor"].get_object()
            ascent, descent = float(descriptor["/Ascent"]), float(descriptor["/Descent"])
            if any(not 32 <= ord(c) < 127 or not 0 <= ord(c) - first < len(widths) for c in run):
                return
            # Leading whitespace may affect the origin. Skip rather than guess.
            if text != run and text.lstrip("\r\n")[:1].isspace():
                return
            width = sum(float(widths[ord(c) - first]) for c in run) * float(size) / 1000
            y0, y1 = descent * float(size) / 1000, ascent * float(size) / 1000
            def point(x, y):
                a, b = x * tm[0] + y * tm[2] + tm[4], x * tm[1] + y * tm[3] + tm[5]
                return a * cm[0] + b * cm[2] + cm[4], a * cm[1] + b * cm[3] + cm[5]
            pts = [point(x, y) for x in (0, width) for y in (y0, y1)]
            boxes.append((run, [min(p[0] for p in pts), min(p[1] for p in pts),
                                max(p[0] for p in pts), max(p[1] for p in pts)]))
        except (KeyError, TypeError, ValueError, AttributeError, IndexError):
            return
    page.extract_text(visitor_text=visit)
    return boxes


def page_records(text, page, metadata, boxes=(), heading_state=None):
    """Yield page and candidate records with exact extracted-text spans."""
    base = dict(metadata, page=page, review_status="unreviewed")
    def record(kind, start, end, heading="", **extra):
        quote = text[start:end]
        matches = [box for run, box in boxes if quote.strip() and quote.strip() in run]
        bbox = matches[0] if len(matches) == 1 else None
        return dict(base, kind=kind, text=quote, quote=quote, start=start, end=end,
                    heading=heading, bbox=bbox, bbox_kind="enclosing_text_run" if bbox else None, **extra)
    yield record("page", 0, len(text), uncertainty=["pdf_text_extraction"])
    lines = _lines(text)
    state = heading_state if heading_state is not None else {}
    heading = state.get("heading", "")
    for i, (line, start, end) in enumerate(lines):
        if _HEADING.fullmatch(line):
            heading = line
            level = len(line.split()[0].strip(". )").split(".")) if line[0].isdigit() else 1
            levels = state.setdefault("levels", {})
            for depth in list(levels):
                if depth >= level:
                    del levels[depth]
            levels[level] = line
            state["heading"] = heading
            yield record("heading", start, end, heading, level=level,
                         hierarchy=[levels[k] for k in sorted(levels)],
                         uncertainty=["heuristic_heading"])
        # Colon-separated labels retain exact source spans.
        label, sep, inline = line.partition(":")
        if sep and _LABEL.search(label) and len(label) <= 100 and inline.strip():
            value = inline.strip()
            yield record("field", start, end, heading, label=label.strip(), value=value,
                         uncertainty=["heuristic_label"])
        elif len(line) <= 100 and _LABEL.search(line) and i + 1 < len(lines):
            next_line, _, next_end = lines[i + 1]
            if not _LABEL.search(next_line) and not _HEADING.fullmatch(next_line):
                value = next_line
                for following, _, following_end in lines[i + 2:i + 5]:
                    if not re.search(r"^(?:[£€$]\s*\d|including VAT|excluding VAT|"
                                     r"\d[\d,.]*\s+(?:including|excluding) VAT)\b|"
                                     r"^[£€$]\s*\d", following, re.I):
                        break
                    value += "\n" + following
                    next_end = following_end
                yield record("field", start, next_end, heading, label=line.rstrip(":"),
                             value=value, uncertainty=["heuristic_label", "possible_wrapping"])
        if _ELIG.search(line):
            yield record("eligibility", start, end, heading, uncertainty=["unreviewed_clause"])
        if _WEIGHT.search(line):
            yield record("weight", start, end, heading, weights=_WEIGHT.findall(line),
                         uncertainty=["association_requires_review"])
        cells = [{"text": m.group(), "x_char": m.start(), "start": start + m.start(),
                  "end": start + m.end()} for m in _CELL.finditer(line)]
        if len(cells) > 1:
            yield record("table_row", start, end, heading, cells=cells,
                         uncertainty=["character_alignment_only", "possible_wrapping"])


def build_index(pdf_path, output_path, *, document_id, procedure_id, lot_id=None, version=None):
    """Create a fresh JSONL index, one PDF page at a time. Never overwrite."""
    from pypdf import PdfReader
    if not document_id or not procedure_id:
        raise ValueError("document_id and procedure_id are required")
    metadata = dict(document_id=document_id, sha256=_digest(pdf_path),
                    procedure_id=procedure_id, lot_id=lot_id, version=version)
    count = 0
    heading_state = {}
    with Path(output_path).open("x", encoding="utf8") as out:
        for page_no, page in enumerate(PdfReader(str(pdf_path)).pages, 1):
            has_contents = "/Contents" in page
            text = (page.extract_text(extraction_mode="layout") or "") if has_contents else ""
            boxes = _text_boxes(page) if has_contents else []
            for item in page_records(text, page_no, metadata, boxes, heading_state):
                out.write(json.dumps(item, ensure_ascii=False) + "\n")
                count += 1
    return count


def iter_index(path, *, document_id=None, procedure_id=None, lot_id=None, version=None):
    """Stream matching records. Unspecified filters are wildcards."""
    filters = dict(document_id=document_id, procedure_id=procedure_id, lot_id=lot_id, version=version)
    with Path(path).open(encoding="utf8") as stream:
        for line in stream:
            item = json.loads(line)
            if all(value is None or item.get(key) == value for key, value in filters.items()):
                yield item
