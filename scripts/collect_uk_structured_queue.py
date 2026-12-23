"""Collect review-only partial suggestions from UK FTS selection criteria."""
import argparse
import gzip
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlencode

import requests

from finetune.schema import validate_target
from scripts.collect_uk_ogl_candidates import (
    API, CONTACT, DOMAIN, LICENSE, PERSON, POLICY, REGISTRY, exclusion_ids, normalize,
)

MONEY = r"(?:GBP\s*|£\s*)([\d,]+(?:\.\d+)?)(?:\s*(million|m|thousand))?"
MONEY_AFTER = r"([\d,]+(?:\.\d+)?)(?:\s*(million|m|thousand))?\s*GBP"
WORDS = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10)
CONDITIONAL = re.compile(r"\b(?:unless|except|where|if|otherwise|lot|consortium|joint venture)\b", re.I)


def number(value):
    return WORDS[value.lower()] if value.lower() in WORDS else int(value)


def money(value, scale):
    amount = float(value.replace(",", "")) * {"million": 1000000, "m": 1000000,
                                             "thousand": 1000, None: 1}[scale.lower() if scale else None]
    return int(amount) if amount.is_integer() else amount


def partials(text):
    found = []

    def add(kind, field, value, quote, note, **attrs):
        target = dict(type=kind, scope="company", mandatory="mandatory",
                      expression=dict(op="ge" if not isinstance(value, bool) else "eq",
                                      field=field, value=value, **attrs))
        if not validate_target(target):
            found.append(dict(excerpt=quote, proposal=target, note=note, family=kind))

    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
        if CONDITIONAL.search(sentence):
            continue
        if not re.search(r"\b(?:must|required|shall|minimum|at least|no less than)\b", sentence, re.I):
            continue
        m = re.search(r"current ratio of (?:no less than |at least )?(\d+(?:\.\d+)?)"
                      r"(?: or more| or greater)?", sentence, re.I)
        if m and re.search(r"no less than|at least|or more|or greater", m[0], re.I):
            add("financial_ratio", "current_ratio", float(m[1]), m[0],
                "Check period and any exceptions in the source context.")
        for label in ("public liability", "employers liability", "employer liability",
                      "professional indemnity", "product liability"):
            prefix = re.escape(label).replace(r"\ ", r"\s+")
            prefix = prefix.replace("employers", "employer['’]?s?")
            pattern = prefix + r"\s+insurance(?: cover)?\s*(?:=|:|of|at least|not less than|-)?\s*"
            m = re.search(pattern + MONEY, sentence, re.I)
            if m:
                value = money(m[1], m[2])
            else:
                m = re.search(pattern + MONEY_AFTER, sentence, re.I)
                value = money(m[1], m[2]) if m else None
            if m:
                add("insurance", "insurance_cover", value, m[0],
                    "Check timing, per-claim limits and alternatives in source context.",
                    currency="GBP", insurance_type=label)
        m = re.search(r"\b(?:bidders?|tenderers?|suppliers?)\s+(?:must|shall|will be required to|are required to)"
                      r"\s+be (?:registered or enrolled|registered|enrolled) in (?:the )?relevant "
                      r"(?:professional or trade|trade or professional|trade|professional) registers?\b",
                      sentence, re.I)
        if m:
            add("legal_status", "trade_register", True, m[0],
                "Check jurisdiction and evidence requirements in source context.")
        m = re.search(r"\b(?:minimum of|at least|provide|submit)\s+(one|two|three|four|five|\d+)\s+"
                      r"(?:examples|projects|contracts)\b.{0,130}?\b(?:last|past|previous)\s+"
                      r"(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:calendar )?years\b",
                      sentence, re.I)
        if m and re.search(r"similar|relevant experience|complet", sentence, re.I):
            add("past_projects", "similar_projects", number(m[1]), m[0],
                "Check similarity, completion and whether examples may be combined.",
                window_years=number(m[2]))
        m = re.search(r"average (?:annual|yearly) turnover (?:of )?(?:at least|a minimum of|no less than)\s*"
                      + MONEY + r"\s+(?:for|over|in) the (?:last|previous|past) "
                      r"(one|two|three|four|five|\d+) (?:financial )?years", sentence, re.I)
        if m:
            add("financial_turnover", "turnover_average", money(m[1], m[2]), m[0],
                "Check turnover definition and period in source context.",
                currency="GBP", window_years=number(m[3]))
    return found


def collect(excluded, limit, year=2024):
    if year not in (2021, 2022, 2023, 2024, 2025):
        raise ValueError("Unsupported archive year")
    archive = f"{REGISTRY}/download?name={year}.jsonl.gz"
    response = requests.get(archive, stream=True, timeout=(15, 90))
    response.raise_for_status()
    rows, seen, procedures = [], set(), set()
    try:
        with gzip.GzipFile(fileobj=response.raw) as stream:
            for line_number, line in enumerate(stream, 1):
                release = json.loads(line)
                ocid = release.get("ocid", "")
                if (not ocid or normalize(ocid) in excluded or ocid in procedures
                        or str(release.get("language", "")).lower() not in ("en", "eng")):
                    continue
                criteria = ((release.get("tender") or {}).get("selectionCriteria") or {}).get("criteria") or []
                for i, item in enumerate(criteria):
                    text = " ".join((item.get("description") or "").split())
                    if (not 45 <= len(text) <= 1200 or CONTACT.search(text)
                            or PERSON.search(text) or DOMAIN.search(text) or text.casefold() in seen):
                        continue
                    suggestions = partials(text)
                    if not suggestions:
                        continue
                    seen.add(text.casefold())
                    procedures.add(ocid)
                    ident = hashlib.sha256((ocid + "\n" + text).encode()).hexdigest()
                    source = dict(publisher="UK Cabinet Office Find a Tender", ocid=ocid,
                        release_id=release.get("id"), release_date=release.get("date"),
                        version=release.get("id"), lot=None, page=None,
                        json_pointer=f"/tender/selectionCriteria/criteria/{i}/description",
                        archive_url=archive, archive_registry=REGISTRY, archive_line=line_number,
                        compiled_record_sha256=hashlib.sha256(line).hexdigest(),
                        record_url=API + "?" + urlencode({"ocid": ocid}), license=LICENSE,
                        publication_policy=POLICY, rights_basis="OCP registry identifies publisher OGL v3.0")
                    rows.append(dict(id=ident, text=text, source=source,
                        partial_suggestions=suggestions, context_review_required=True,
                        status="unreviewed", training_approved=False))
                    break
                if len(rows) >= limit:
                    break
    finally:
        response.close()
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exclude", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--blind-out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--year", type=int, choices=(2021, 2022, 2023, 2024, 2025), default=2024)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if any(p.resolve().is_relative_to(root) for p in (args.out, args.blind_out)):
        parser.error("Keep source records outside the repository")
    if not 1 <= args.limit <= 200 or args.out == args.blind_out:
        parser.error("Invalid bounds or output paths")
    rows = collect(exclusion_ids(args.exclude), args.limit, args.year)
    with args.out.open("x", encoding="utf8") as queue, args.blind_out.open("x", encoding="utf8") as blind:
        for row in rows:
            queue.write(json.dumps(row, ensure_ascii=False) + "\n")
            blind.write(json.dumps({k: row[k] for k in ("id", "text", "source")}, ensure_ascii=False) + "\n")
    print(f"Collected {len(rows)} review-only snippets")


if __name__ == "__main__":
    main()
