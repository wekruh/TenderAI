"""Optional PDF geometry sidecar. Requires a locally installed pdfplumber.

Coordinates are pdfplumber page coordinates (x0, top, x1, bottom), in points.
Detected tables are candidates and may contain missing or misaligned cells.
"""
import json
from pathlib import Path

from app.stage19_index import _digest


def page_geometry(page, page_no, metadata, table_strategy="lines"):
    """Preserve detected words and table cell geometry without filling gaps."""
    def box(obj):
        return [obj[k] for k in ("x0", "top", "x1", "bottom")]

    words = [{"text": word["text"], "bbox": box(word)}
             for word in page.extract_words()]
    tables = []
    if table_strategy == "lines":
        settings = {}
    elif table_strategy == "text":
        settings = {"vertical_strategy": "text", "horizontal_strategy": "text",
                    "min_words_vertical": 2, "min_words_horizontal": 1}
    else:
        raise ValueError("table_strategy must be lines or text")
    for table_no, table in enumerate(page.find_tables(settings)):
        values = table.extract()
        rows = []
        for row_no, row in enumerate(table.rows):
            cells = []
            for col_no, cell in enumerate(row.cells):
                value = values[row_no][col_no] if row_no < len(values) and col_no < len(values[row_no]) else None
                cells.append({"column": col_no, "bbox": list(cell) if cell else None,
                              "text": value})
            rows.append({"row": row_no, "cells": cells})
        tables.append({"table": table_no, "bbox": list(table.bbox), "rows": rows,
                       "uncertainty": ["automatic_table_detection", "unreviewed"]})
    return dict(metadata, page=page_no, width=page.width, height=page.height,
                coordinate_system="x0_top_x1_bottom_points", table_strategy=table_strategy,
                words=words, tables=tables,
                review_status="unreviewed")


def build_geometry(pdf_path, output_path, *, document_id, procedure_id,
                   lot_id=None, version=None, pages=None, table_strategy="lines"):
    """Write a fresh sidecar serially, optionally restricted to physical pages."""
    import pdfplumber
    if not document_id or not procedure_id:
        raise ValueError("document_id and procedure_id are required")
    metadata = dict(document_id=document_id, procedure_id=procedure_id, lot_id=lot_id,
                    version=version, sha256=_digest(pdf_path))
    selected = set(pages) if pages is not None else None
    count = 0
    with pdfplumber.open(pdf_path) as pdf, Path(output_path).open("x", encoding="utf8") as out:
        for page_no, page in enumerate(pdf.pages, 1):
            if selected is not None and page_no not in selected:
                continue
            out.write(json.dumps(page_geometry(page, page_no, metadata, table_strategy), ensure_ascii=False) + "\n")
            page.close()
            count += 1
    return count
