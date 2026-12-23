"""Inspect source coverage and suggest unreviewed excerpts on screened pages."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from scripts.draft_v6_candidates import suggest_for_review, group_similar_drafts


TOPICS = (
    ("financial_turnover", r"turnover|revenue|financial standing"),
    ("insurance", r"insurance|insured"),
    ("past_projects", r"similar (?:contracts|projects|services)|references|past projects|experience in"),
    ("staff_experience", r"years? (?:of |['’] )?(?:professional )?experience"),
    ("certification", r"certificat(?:e|es|ion|ions)|ISO[/ ]"),
    ("staff_qualification", r"qualifications?|degree|personnel|experts"),
    ("legal_status", r"exclusion|register|economic operator"),
)
MODAL = re.compile(r"\b(?:shall|must|required|minimum|at least|at most|demonstrate|provide evidence)\b", re.I)


def propose(text):
    if not MODAL.search(text):
        return None
    topics = [kind for kind, pattern in TOPICS if re.search(r"\b(?:" + pattern + r")\b", text, re.I)]
    if not topics:
        return None
    target, note = suggest_for_review(text)
    if target:
        return target, note
    kind = topics[0] if len(topics) == 1 else "other"
    return dict(type=kind, scope="unknown", mandatory="unclear", expression=None), (
        "Broad retrieval suggestion only. Check context, relevance, scope, logic and expression.")


def segments(page):
    text = " ".join(page.split())
    return [s for s in re.split(r"(?<=[.!?;])\s+(?=[A-Z])", text) if 45 <= len(s) <= 650]


def main():
    from pypdf import PdfReader
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if any(p.resolve().is_relative_to(root) for p in (args.out, args.summary)):
        parser.error("Outputs must be outside repository")
    audit = json.loads(args.audit.read_text(encoding="utf8"))
    sources = {r["sha256"]: r for r in map(json.loads, args.manifest.read_text(encoding="utf8").splitlines())}
    rows, counts = [], dict(documents=0, all_pages=0, screened_pages=0, screened_candidates=0)
    seen = set()
    for doc in audit["documents"]:
        if set(doc["group_reasons"]) - {"unconfirmed_rights"} or not doc.get("tentative_partition"):
            continue
        src = sources[doc["sha256"]]
        path = Path(src["local_path"])
        if hashlib.sha256(path.read_bytes()).hexdigest() != doc["sha256"]:
            raise ValueError("PDF hash mismatch")
        pages = PdfReader(path).pages
        counts["documents"] += 1
        counts["all_pages"] += len(pages)
        # Only previously screened pages may contribute drafts.
        for p in doc["evidence_pages"]:
            counts["screened_pages"] += 1
            for sentence in segments(pages[p - 1].extract_text() or ""):
                proposal = propose(sentence)
                if not proposal or sentence.casefold() in seen:
                    continue
                seen.add(sentence.casefold())
                target, note = proposal
                rows.append(dict(id=hashlib.sha256(f"{doc['sha256']}:{p}:{sentence}".encode()).hexdigest(),
                    document_path=str(path.resolve()), document=doc["document"], procedure=doc["procedure"],
                    lot=doc.get("lot"), version=doc.get("version"), page=p, excerpt=sentence,
                    candidate=target, source_url=src["source_url"], sha256=doc["sha256"],
                    review_status="unreviewed", rights="unknown", group=doc["group"],
                    tentative_partition=doc["tentative_partition"], training_approved=False, draft_note=note))
    counts["screened_candidates"] = len(rows)
    group_similar_drafts(rows)
    with args.out.open("x", encoding="utf8") as f:
        for row in rows[:300]:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    counts["queued"] = min(300, len(rows))
    counts["training_approved"] = 0
    with args.summary.open("x", encoding="utf8") as f:
        json.dump(counts, f, indent=2)
    print(counts)


if __name__ == "__main__":
    main()
