"""Collect unreviewed, source-linked UK procurement snippets from the FTS API."""
import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlparse

import requests

API = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
LICENSE = "http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"
POLICY = "https://www.gov.uk/government/publications/open-contracting"
REGISTRY = "https://data.open-contracting.org/en/publication/41"
PERSON = re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+|"
                    r"\b[A-Z][a-z]+,\s*[A-Z][a-z]+\b")
DOMAIN = re.compile(r"\b[a-z0-9-]+\.(?:com|org|gov\.uk|co\.uk|net)\b", re.I)
SIGNAL = re.compile(
    r"\b(turnover|insurance|certificat(?:e|ion|ions)|experience|projects?|contracts?|"
    r"qualified|qualification|licen[cs]e|register|exclusion|accreditation|financial capacity|"
    r"professional capacity|language|years? of)\b", re.I)
REQUIRED = re.compile(r"\b(must|shall|minimum|at least|required|requires?|mandatory|"
                      r"no less than|not less than|hold|holds)\b", re.I)
CONTACT = re.compile(r"@|https?://|\b(?:tel(?:ephone)?|phone|email|contact person)\b|"
                     r"\b(?:\+44|0\d{3,4}[ -])\d", re.I)
PLACEHOLDER = re.compile(r"^(?:as (?:stated|set out|detailed|specified)|see |please (?:see|refer)|"
                         r"refer to |n/?a\b|not applicable\b)", re.I)


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def exclusion_ids(paths):
    result = set()
    for path in paths:
        text = path.read_text(encoding="utf8")
        try:
            rows = json.loads(text)
            if isinstance(rows, dict):
                rows = [rows]
        except json.JSONDecodeError:
            rows = [json.loads(s) for s in text.splitlines() if s.strip()]
        for row in rows:
            for obj in (row, row.get("metadata") or {}, row.get("source") or {}):
                for key in ("procedure", "procedure_hint", "ocid", "tender_id"):
                    if obj.get(key):
                        result.add(normalize(obj[key]))
    return result


def candidates(release, package_url, excluded, compiled=False):
    ocid = release.get("ocid", "")
    tender = release.get("tender") or {}
    tender_id = tender.get("id", "")
    if not ocid or normalize(ocid) in excluded or (tender_id and normalize(tender_id) in excluded):
        return
    if not (("compiled" if compiled else "tender") in release.get("tag", [])):
        return
    locations = []
    for i, item in enumerate((tender.get("selectionCriteria") or {}).get("criteria") or []):
        locations.append((f"/tender/selectionCriteria/criteria/{i}/description",
                          item.get("description"), None))
    if isinstance(tender.get("conditionsOfParticipation"), str):
        locations.append(("/tender/conditionsOfParticipation", tender["conditionsOfParticipation"], None))
    for i, lot in enumerate(tender.get("lots") or []):
        for j, item in enumerate((lot.get("selectionCriteria") or {}).get("criteria") or []):
            locations.append((f"/tender/lots/{i}/selectionCriteria/criteria/{j}/description",
                              item.get("description"), lot.get("id")))
    for pointer, value, lot in locations:
        if not isinstance(value, str):
            continue
        text = " ".join(value.split())
        if (not 45 <= len(text) <= 1200 or CONTACT.search(text) or PLACEHOLDER.search(text)
                or not SIGNAL.search(text) or not REQUIRED.search(text)):
            continue
        key = hashlib.sha256((ocid + "\n" + pointer + "\n" + text).encode()).hexdigest()
        yield dict(id=key, text=text, source=dict(
            publisher="UK Cabinet Office Find a Tender", ocid=ocid, tender_id=tender_id,
            release_id=release.get("id"), release_date=release.get("date"),
            version=release.get("id"), lot=lot, page=None, json_pointer=pointer,
            package_url=package_url, record_url=API + "?" + urlencode({"ocid": ocid}),
            license=LICENSE, publication_policy=POLICY,
            rights_basis="OCDS package declares OGL v3.0; third-party rights excluded"),
            review_status="unreviewed", training_approved=False)


def collect(start, end, excluded, limit=150, max_pages=40):
    url = API + "?" + urlencode({"updatedFrom": start, "updatedTo": end, "limit": 100})
    rows, seen, procedures = [], set(), {}
    for _ in range(max_pages):
        if urlparse(url).hostname != "www.find-tender.service.gov.uk":
            raise ValueError("Unexpected pagination host")
        response = requests.get(url, timeout=35)
        response.raise_for_status()
        package = response.json()
        if package.get("license") not in (LICENSE, LICENSE.replace("http:", "https:")):
            raise ValueError("Package does not declare OGL v3.0")
        for release in package.get("releases", []):
            for row in candidates(release, response.url, excluded):
                ocid = row["source"]["ocid"]
                key = hashlib.sha256(row["text"].casefold().encode()).hexdigest()
                if key in seen or procedures.get(ocid, 0) >= 3:
                    continue
                seen.add(key)
                procedures[ocid] = procedures.get(ocid, 0) + 1
                rows.append(row)
                if len(rows) >= limit:
                    return rows
        url = (package.get("links") or {}).get("next")
        if not url:
            break
        time.sleep(0.2)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-date", required=True)
    parser.add_argument("--to-date", required=True)
    parser.add_argument("--exclude", type=Path, action="append", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=150)
    parser.add_argument("--max-pages", type=int, default=40)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Keep source records outside the repository")
    if not 1 <= args.limit <= 200 or not 1 <= args.max_pages <= 60:
        parser.error("Collection bounds exceeded")
    rows = collect(args.from_date, args.to_date, exclusion_ids(args.exclude), args.limit, args.max_pages)
    with args.out.open("x", encoding="utf8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Collected {len(rows)} unreviewed snippets")


if __name__ == "__main__":
    main()
