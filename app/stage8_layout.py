"""Experimental PDF layout context. Extracted document text is untrusted."""
import re
from functools import lru_cache
from pathlib import Path


def _norm(text):
    return " ".join(str(text).casefold().split())


def parse_layout(text, page):
    """Preserve layout lines and aligned cells without inventing missing values."""
    lines = (text or "").splitlines()
    records = []
    heading = ""
    header = []
    starts = []
    for line in lines:
        cells = [(m.start(), m.group().strip()) for m in
                 re.finditer(r"\S+(?: {1,2}\S+)*", line)]
        if not cells:
            continue
        values = [v for _, v in cells]
        if len(cells) == 1:
            if len(values[0]) < 110 and (values[0].isupper() or
                    re.search(r"\b(specification|schedule|scope|table|contract)\b", values[0], re.I)):
                heading = values[0]
            records.append({"page": page, "kind": "text", "text": line.strip(), "heading": heading})
            continue
        if all(re.search(r"[A-Za-z]", v) for v in values) and any(
            re.search(r"\b(price|cost|rate|frequency|quantity|description|item|charge|works|times|unit|total)\b", v, re.I)
            for v in values):
            header, starts = values, [x for x, _ in cells]
            records.append({"page": page, "kind": "header", "text": line.strip(),
                            "heading": heading, "columns": values})
            continue
        columns = []
        if starts:
            columns = [None] * len(starts)
            for pos, value in cells:
                idx = min(range(len(starts)), key=lambda i: abs(starts[i] - pos))
                if abs(starts[idx] - pos) > 8 or columns[idx] is not None:
                    columns = []
                    break
                columns[idx] = value
        records.append({"page": page, "kind": "table_row" if columns else "aligned_text",
                        "text": line.strip(), "heading": heading,
                        "columns": header if columns else [], "cells": columns or values})
    return records


@lru_cache(maxsize=16)
def extract_layout(pdf_path):
    from pypdf import PdfReader
    result = []
    for page, item in enumerate(PdfReader(str(pdf_path)).pages, 1):
        result.extend(parse_layout(item.extract_text(extraction_mode="layout") or "", page))
    return result


def enrich_evidence(evidence, pdf_path):
    """Attach matching same-page layout records; never overwrite original evidence."""
    records = extract_layout(str(Path(pdf_path).resolve()))
    output = []
    for item in evidence:
        copy = dict(item)
        text = _norm(item.get("text", ""))
        page = item.get("page")
        matches = []
        for record in records:
            if record["page"] != page or record["kind"] not in ("table_row", "aligned_text"):
                continue
            line = _norm(record["text"])
            if line and line in text:
                matches.append(record)
        copy["layout_context"] = matches
        if matches:
            copy["layout_uncertainty"] = (
                "Column alignment is approximate. Null means no text detected, "
                "not zero or free. Wrapped rows may be incomplete."
            )
        output.append(copy)
    return output


_MONEY = re.compile(
    r"(?P<symbol>[£€$])\s*(?P<before>\d[\d,]*(?:\.\d+)?)"
    r"|(?P<after>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>GBP|EUR|USD|pounds?|euros?|dollars?)\b",
    re.I,
)
_PRICE = re.compile(r"\b(price|cost|fee|charge|rate|payment|amount|payable)\b", re.I)
_BARE_PRICE = re.compile(
    r"\b(?:price|cost|fee|charge|rate|payment|amount)\s*"
    r"(?:is|was|of|equals|:|=)\s*(\d+(?:\.\d+)?)\b"
    r"(?![\d/-]|\s*(?:days?|months?|years?|times|cuts?|visits?)\b)", re.I)


def _money_values(text):
    units = {"£": "GBP", "€": "EUR", "$": "USD", "POUND": "GBP",
             "POUNDS": "GBP", "EURO": "EUR", "EUROS": "EUR",
             "DOLLAR": "USD", "DOLLARS": "USD"}
    return {(m.group("before") or m.group("after")).replace(",", "") + ":" +
            units.get((m.group("symbol") or m.group("unit")).upper(),
                      (m.group("symbol") or m.group("unit")).upper())
            for m in _MONEY.finditer(text or "")}


def check_price_support(answer, evidence):
    """Screen explicit monetary claims against source amounts and price labels.

    Approximate table alignment cannot establish a price without a filled cell.
    This check does not establish semantic entailment.
    """
    claimed = _money_values(answer)
    if not claimed:
        bare = _BARE_PRICE.search(answer or "")
        if bare and not (len(bare.group(1)) == 4 and 1900 <= int(bare.group(1)) <= 2100):
            return False, "price_without_explicit_currency"
        return True, "no_explicit_money"
    supported = set()
    for item in evidence:
        rows = item.get("layout_context") or []
        if rows:
            for row in rows:
                for label, cell in zip(row.get("columns") or [], row.get("cells") or []):
                    if cell and _PRICE.search(label):
                        supported.update(_money_values(cell))
                        currency = re.search(r"£|€|\$|\b(?:GBP|EUR|USD)\b", label, re.I)
                        if currency and re.fullmatch(r"\d[\d,]*(?:\.\d+)?", cell.strip()):
                            supported.update(_money_values(currency.group() + cell)
                                             if currency.group() in "£€$"
                                             else _money_values(cell + " " + currency.group()))
            continue
        # Without a table row, require an explicit monetary amount and price
        # wording in the same sentence. Do not interpret bare numbers as money.
        for sentence in re.split(r"[\n;]|(?<=[.!?])\s+", item.get("text", "")):
            if _PRICE.search(sentence):
                supported.update(_money_values(sentence))
    if not claimed <= supported:
        return False, "missing_price_and_currency_support"
    return True, "explicit_price_candidate"
