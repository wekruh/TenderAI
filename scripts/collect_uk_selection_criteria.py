"""Collect bounded UK notice criteria as unreviewed source proposals."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlparse

ENDPOINT = "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages"
OGL = "http://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"


def extract(package):
    if package.get("license", "").rstrip("/") != OGL.rstrip("/"):
        raise ValueError("Unexpected publication license")
    rows = []
    for release in package.get("releases", []):
        tender = release.get("tender") or {}
        criteria = (tender.get("selectionCriteria") or {}).get("criteria") or []
        for index, criterion in enumerate(criteria):
            description = criterion.get("description")
            if not isinstance(description, str) or not description.strip():
                continue
            source = {"ocid": release.get("ocid"), "release_id": release.get("id"),
                      "date": release.get("date"), "criterion_index": index}
            if not source["ocid"] or not source["release_id"]:
                continue
            rows.append({**source, "description": description, "publisher_type": criterion.get("type"),
                         "applies_to": criterion.get("appliesTo"), "license": OGL,
                         "review_status": "unreviewed", "training_approved": False,
                         "source_sha256": hashlib.sha256(description.encode("utf8")).hexdigest()})
    return rows


def main():
    import requests
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--start", default="2026-12-01T00:00:00")
    parser.add_argument("--end", default="2026-12-02T00:00:00")
    parser.add_argument("--pages", type=int, default=10)
    args = parser.parse_args()
    if not 1 <= args.pages <= 20:
        parser.error("Pages must be between 1 and 20")
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Store notice data outside the repository")
    url = ENDPOINT
    params = {"updatedFrom": args.start, "updatedTo": args.end, "limit": 100}
    seen = set()
    releases = 0
    processes = set()
    with args.out.open("x", encoding="utf8") as stream:
        for _ in range(args.pages):
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            package = response.json()
            releases += len(package.get("releases", []))
            processes.update(r["ocid"] for r in package.get("releases", []) if r.get("ocid"))
            for row in extract(package):
                key = row["ocid"], row["release_id"], row["criterion_index"]
                if key not in seen:
                    seen.add(key)
                    row["source_url"] = response.url
                    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
            stream.flush()
            url = (package.get("links") or {}).get("next")
            if not url:
                break
            if urlparse(url).netloc != urlparse(ENDPOINT).netloc or urlparse(url).path != urlparse(ENDPOINT).path:
                raise ValueError("Unexpected pagination URL")
            params = None
            time.sleep(1)
    print(f"Releases: {releases}; processes: {len(processes)}; unreviewed criteria: {len(seen)}; training approved: 0")


if __name__ == "__main__":
    main()
