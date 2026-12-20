"""Experimental PDF table extraction using layout column positions."""
import re
from functools import lru_cache

_FIELDS = {
    "description": r"\b(description|works|item|activity|operation)\b",
    "quantity": r"\b(quantity|qty|number)\b",
    "frequency": r"\b(frequency|times|interval)\b",
    "price": r"\b(price|cost|rate|charge|fee)\b",
    "unit": r"\b(unit|units|measure)\b",
}


def _field(header):
    matches = [field for field, pattern in _FIELDS.items()
               if re.search(pattern, header, re.I)]
    return matches[0] if len(matches) == 1 else None


def _segments(line):
    return [(m.start(), m.group().strip()) for m in
            re.finditer(r"\S+(?: {1,2}\S+)*", line)]


def parse_table_page(text, page):
    """Slice by header positions. Wrapped lines remain approximate candidates."""
    rows, header, starts, heading = [], [], [], ""
    previous = None
    for line in (text or "").splitlines():
        parts = _segments(line)
        if not parts:
            continue
        labels = [v for _, v in parts]
        recognized = {_field(v) for v in labels if len(v.split()) <= 5} - {None}
        if len(recognized) >= 2:
            header = labels
            starts = [p for p, _ in parts]
            previous = None
            continue
        if not header:
            if len(labels) == 1 and len(labels[0]) < 110 and (
                    labels[0].isupper() or re.search(
                        r"\b(specification|schedule|scope|contract)\b", labels[0], re.I)):
                heading = labels[0]
            continue
        # A new section or prose line outside a table terminates the table.
        if len(parts) == 1 and len(line.strip()) > 100:
            header, starts, previous = [], [], None
            continue
        cells = [line[start:starts[i+1] if i+1 < len(starts) else None].strip() or None
                 for i, start in enumerate(starts)]
        if line[:starts[0]].strip():
            cells[0] = line[:starts[1] if len(starts) > 1 else None].strip() or None
        # A quantity marks a new row. Other lines may continue a wrapped row.
        q = [i for i, h in enumerate(header) if _field(h) == "quantity"]
        new_row = any(cells[i] for i in q)
        if previous is not None and not new_row:
            previous["text"] += "\n" + line.strip()
            for i, cell in enumerate(cells):
                if cell:
                    previous["cells"][i] = " ".join(filter(None, [previous["cells"][i], cell]))
            continue
        if not new_row:
            continue
        previous = {"page": page, "text": line.strip(), "heading": heading,
                    "headers": list(header), "cells": cells}
        rows.append(previous)
    return rows


@lru_cache(maxsize=16)
def _rows(pdf_path):
    from pypdf import PdfReader
    return [row for page, item in enumerate(PdfReader(str(pdf_path)).pages, 1)
            for row in parse_table_page(item.extract_text(extraction_mode="layout") or "", page)]


def extract_tables(pdf_path, document_id, procedure_id=None, lot_id=None, version=None):
    """Return candidates with original text and nullable fields. Alignment is approximate."""
    output = []
    for record in _rows(str(pdf_path)):
        headers, cells = record["headers"], record["cells"]
        fields, ambiguous = {}, []
        for field in _FIELDS:
            matches = [i for i, h in enumerate(headers) if _field(h) == field]
            if field == "description" and not matches:
                matches = [0] if _field(headers[0]) is None else []
            fields[field] = cells[matches[0]] if len(matches) == 1 else None
            if len(matches) > 1:
                ambiguous.append(field)
        output.append({**record, **fields, "document_id": document_id,
                       "procedure_id": procedure_id, "lot_id": lot_id, "version": version,
                       "uncertainty": ["approximate_column_alignment", "possible_wrapped_rows"] +
                           ["ambiguous_" + field for field in ambiguous]})
    return output
