"""Verify review queue source records and flag possible process aliases."""
import argparse
import gzip
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import requests

from finetune.schema import validate_target
from scripts.collect_uk_ogl_candidates import exclusion_ids, normalize

REGISTRY = "https://data.open-contracting.org/en/publication/41"
ARCHIVES = {f"{REGISTRY}/download?name={year}.jsonl.gz" for year in range(2021, 2026)}


def audit(rows, excluded, fetch=None):
    by_archive = defaultdict(lambda: defaultdict(list))
    errors, aliases, fingerprints = [], [], defaultdict(set)
    for row in rows:
        s = row["source"]
        if s["archive_url"] not in ARCHIVES or not isinstance(s["archive_line"], int):
            raise ValueError("Unexpected archive reference")
        by_archive[s["archive_url"]][s["archive_line"]].append(row)
        if row.get("training_approved") is not False or row.get("status") != "unreviewed":
            errors.append((row["id"], "review_state"))
        for suggestion in row["partial_suggestions"]:
            if (validate_target(suggestion["proposal"])
                    or suggestion["excerpt"] not in row["text"]):
                errors.append((row["id"], "invalid_suggestion"))
    for url, wanted in by_archive.items():
        response = None
        if fetch:
            stream = fetch(url)
        else:
            response = requests.get(url, stream=True, timeout=(15, 90))
            response.raise_for_status()
            stream = response.raw
        remaining = set(wanted)
        try:
            with gzip.GzipFile(fileobj=stream) as archive:
                for number, line in enumerate(archive, 1):
                    if number not in wanted:
                        continue
                    record = json.loads(line)
                    for row in wanted[number]:
                        s = row["source"]
                        if (hashlib.sha256(line).hexdigest() != s["compiled_record_sha256"]
                                or record.get("ocid") != s["ocid"]
                                or record.get("id") != s["release_id"]
                                or record.get("date") != s["release_date"]):
                            errors.append((row["id"], "source_identity"))
                        value = record
                        try:
                            for part in s["json_pointer"].strip("/").split("/"):
                                value = value[int(part)] if isinstance(value, list) else value[part]
                            if " ".join(value.split()) != row["text"]:
                                errors.append((row["id"], "source_text"))
                        except (KeyError, IndexError, TypeError, ValueError):
                            errors.append((row["id"], "source_pointer"))
                        tender = record.get("tender") or {}
                        refs = [record.get("ocid"), tender.get("id")]
                        refs.extend(p.get("identifier") for p in record.get("relatedProcesses", []) or [])
                        if any(normalize(x) in excluded for x in refs if x):
                            aliases.append(row["id"])
                        buyer = (record.get("buyer") or {}).get("id")
                        title = tender.get("title")
                        if buyer and title:
                            fingerprint = hashlib.sha256((str(buyer) + "|" + normalize(title)).encode()).hexdigest()
                            fingerprints[fingerprint].add(s["ocid"])
                    remaining.remove(number)
                    if not remaining:
                        break
        finally:
            if response:
                response.close()
        errors.extend((url, f"missing_line_{n}") for n in remaining)
    duplicate_groups = [sorted(v) for v in fingerprints.values() if len(v) > 1]
    return dict(rows=len(rows), archives=len(by_archive), errors=errors,
                possible_reserved_alias_ids=aliases,
                same_buyer_title_groups=duplicate_groups,
                note="Buyer/title matches are screening flags, not proof of identity.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--exclude", type=Path, action="append", required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.report.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Keep source audit outside the repository")
    rows = [json.loads(s) for s in args.input.read_text(encoding="utf8").splitlines() if s.strip()]
    result = audit(rows, exclusion_ids(args.exclude))
    with args.report.open("x", encoding="utf8") as f:
        json.dump(result, f, indent=2)
    print(f"Audited {len(rows)} rows with {len(result['errors'])} errors")
    if result["errors"] or result["possible_reserved_alias_ids"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
