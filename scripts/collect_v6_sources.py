"""Collect candidate public EU procurement PDFs without approving annotations.

Input is a JSON array of official URLs. Files and manifests stay in a local
directory outside the repository. Requires pypdf for page inspection.
"""
import argparse
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from pypdf import PdfReader

HOSTS = ("europa.eu",)
CUES = re.compile(
    r"selection criteria|minimum level of capacity|financial capacity|"
    r"technical and professional capacity|turnover|similar contracts|"
    r"professional capacity", re.I
)


def collect(url, directory):
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or not any(
        parsed.hostname == host or (parsed.hostname or "").endswith("." + host)
        for host in HOSTS
    ):
        raise ValueError("Expected official EU HTTPS source")
    request = urllib.request.Request(url, headers={"User-Agent": "TenderAI-academic/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        final = urllib.parse.urlparse(response.url)
        if final.scheme != "https" or not (final.hostname or "").endswith(".europa.eu"):
            raise ValueError("Unexpected redirect")
        data = response.read(30 * 1024 * 1024 + 1)
    if len(data) > 30 * 1024 * 1024 or not data.startswith(b"%PDF-"):
        raise ValueError("Not a bounded PDF")
    digest = hashlib.sha256(data).hexdigest()
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for number, page in enumerate(reader.pages, 1):
        if CUES.search(page.extract_text() or ""):
            pages.append(number)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (digest + ".pdf")
    if not path.exists():
        path.write_bytes(data)
    return dict(source_url=url, sha256=digest, local_path=str(path.resolve()),
                document=digest, procedure=None, pages=len(reader.pages),
                language="unknown", rights="unknown", review_status="unreviewed",
                evidence_pages=pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--urls", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    urls = json.loads(args.urls.read_text(encoding="utf-8-sig"))
    with (args.out / "candidates.jsonl").open("w", encoding="utf-8") as output:
        for url in dict.fromkeys(urls):
            try:
                row = collect(url, args.out)
                output.write(json.dumps(row) + "\n")
                output.flush()
                print("Downloaded", url, flush=True)
            except Exception as exc:
                print("Failed", url, str(exc), flush=True)


if __name__ == "__main__":
    main()
