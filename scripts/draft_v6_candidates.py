"""Create conservative, unreviewed local drafts from a quarantined split audit.

These rule suggestions are not labels or permission to train. Never export
them to training. The output must be a new file outside the repository.
"""
import argparse
import difflib
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from finetune.schema import validate_target

WORDS = dict(one=1, two=2, three=3, four=4, five=5, six=6,
             seven=7, eight=8, nine=9, ten=10)
NUMBER = r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)"
PROJECTS = re.compile(
    rf"\b(?:at least|minimum(?: of)?)\s+({NUMBER})\s+"
    r"(?:(?:similar|comparable|relevant|successfully completed)\s+)?(?:projects|contracts)\b", re.I)
EXPERIENCE = re.compile(
    rf"\b(?:at least|minimum(?: of)?)\s+({NUMBER})\s+years?\s+"
    r"(?:of\s+)?(?:professional\s+)?experience\b", re.I)
ISO = re.compile(r"\bISO(?:/IEC)?\s+(\d{4,5})(?::\d{4})?\b", re.I)
TURNOVER = re.compile(
    r"\b(?:minimum (?:average annual|annual average) turnover of the tenderer)"
    r"\s+shall be (?:of\s+)?([\d,]+(?:\.\d{2})?)\s*EUR\b", re.I)


def number(value):
    return int(value) if value.isdigit() else WORDS[value.lower()]


def suggest(sentence):
    """Return a partial suggestion only for explicit, narrow patterns."""
    if re.search(r"\b(?:unless|except|either|or|not|optional|may|should)\b", sentence, re.I):
        return None
    mandatory = "mandatory" if re.search(r"\b(?:shall|must|required)\b", sentence, re.I) else "unclear"
    if mandatory == "unclear":
        return None
    matches = (list(PROJECTS.finditer(sentence)) + list(EXPERIENCE.finditer(sentence))
               + list(ISO.finditer(sentence)) + list(TURNOVER.finditer(sentence)))
    if len(matches) != 1:
        return None
    match = matches[0]
    if TURNOVER.fullmatch(match.group()):
        kind, scope = "financial_turnover", "company"
        amount = float(match[1].replace(",", ""))
        expr = dict(op="ge", field="turnover_average",
                    value=int(amount) if amount.is_integer() else amount, currency="EUR")
    elif PROJECTS.fullmatch(match.group()):
        if not re.search(r"\b(?:tenderer|economic operator|contractor)\b", sentence, re.I):
            return None
        kind, scope = "past_projects", "company"
        expr = dict(op="ge", field="similar_projects", value=number(match[1]))
    elif EXPERIENCE.fullmatch(match.group()):
        if not re.search(r"\b(?:staff|expert|experts|manager|managers|personnel)\b", sentence, re.I):
            return None
        kind, scope = "staff_experience", "staff"
        expr = dict(op="ge", field="experience_years", value=number(match[1]))
    else:
        if not re.search(r"\bcertification\b", sentence, re.I):
            return None
        kind, scope = "certification", "unknown"
        expr = dict(op="contains", field="certifications", value="ISO " + match[1])
    if expr["field"] in ("turnover_average", "similar_projects"):
        window = re.search(rf"\b(?:last|past)\s+({NUMBER})\s+(?:financial\s+)?years?\b", sentence, re.I)
        if window:
            expr["window_years"] = number(window[1])
    target = dict(type=kind, scope=scope, mandatory=mandatory, expression=expr)
    return None if validate_target(target) else target


def suggest_for_review(sentence):
    target = suggest(sentence)
    if target:
        return target, "Rule suggestion; verify all qualifiers against the source."
    # Leave the expression unresolved when the schema cannot safely encode
    # the full condition. A reviewer must complete it before any use.
    if not re.search(r"\b(?:tenderer|economic operator)\b", sentence, re.I):
        return None, None
    if not re.search(r"\b(?:shall|must)\b", sentence, re.I):
        return None, None
    if re.search(r"\b(?:not|unless|except|may|optional)\b", sentence, re.I):
        return None, None
    if re.search(r"\bturnover\b", sentence, re.I):
        kind = "financial_turnover"
    elif re.search(r"\b(?:similar projects|completed projects|similar contracts)\b", sentence, re.I):
        kind = "past_projects"
    else:
        return None, None
    return dict(type=kind, scope="company", mandatory="mandatory", expression=None), (
        "Expression unresolved. Review threshold, period, scope and logic.")


def group_similar_drafts(rows):
    """Keep similar excerpt groups in one tentative partition."""
    parent = {r["group"]: r["group"] for r in rows}

    def find(group):
        while parent[group] != group:
            group = parent[group]
        return group

    for i, a in enumerate(rows):
        for b in rows[i + 1:]:
            if difflib.SequenceMatcher(None, a["excerpt"].casefold(), b["excerpt"].casefold()).ratio() > 0.8:
                left, right = find(a["group"]), find(b["group"])
                parent[max(left, right)] = min(left, right)
    components = defaultdict(list)
    for row in rows:
        components[find(row["group"])].append(row)
    priority = {"train": 0, "valid": 1, "test": 2}
    for members in components.values():
        groups = sorted({r["group"] for r in members})
        if len(groups) == 1:
            continue
        merged = hashlib.sha256(":".join(groups).encode()).hexdigest()
        partition = max((r["tentative_partition"] for r in members), key=priority.__getitem__)
        for row in members:
            row["source_group"] = row["group"]
            row["source_tentative_partition"] = row["tentative_partition"]
            row["group"] = merged
            row["tentative_partition"] = partition


def main():
    from pypdf import PdfReader
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.out.resolve().is_relative_to(root):
        parser.error("Output must be outside the repository")
    audit = json.loads(args.audit.read_text(encoding="utf8"))
    manifest = {r["sha256"]: r for r in map(json.loads, args.manifest.read_text(encoding="utf8").splitlines())}
    groups = defaultdict(list)
    seen = set()
    for doc in audit["documents"]:
        if set(doc["group_reasons"]) - {"unconfirmed_rights"} or not doc.get("tentative_partition"):
            continue
        source = manifest[doc["sha256"]]
        path = Path(source["local_path"])
        if hashlib.sha256(path.read_bytes()).hexdigest() != doc["sha256"]:
            raise ValueError("Source hash mismatch")
        reader = PdfReader(path)
        for page in doc["evidence_pages"]:
            text = " ".join((reader.pages[page - 1].extract_text() or "").split())
            for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text):
                if not 45 <= len(sentence) <= 450:
                    continue
                target, note = suggest_for_review(sentence)
                normalized = sentence.casefold()
                if not target or normalized in seen:
                    continue
                seen.add(normalized)
                ident = hashlib.sha256(f"{doc['sha256']}:{page}:{sentence}".encode()).hexdigest()
                groups[doc["group"]].append(dict(
                    id=ident, document_path=str(path.resolve()), document=doc["document"],
                    procedure=doc["procedure"], lot=doc.get("lot"), version=doc.get("version"),
                    page=page, excerpt=sentence, candidate=target, source_url=source["source_url"],
                    sha256=doc["sha256"], review_status="unreviewed", rights="unknown",
                    group=doc["group"], tentative_partition=doc["tentative_partition"],
                    training_approved=False, draft_note=note))
    result = []
    # Round robin prevents one long document dominating the draft queue.
    for index in range(max(map(len, groups.values()), default=0)):
        for group in sorted(groups):
            if index < len(groups[group]) and len(result) < 300:
                result.append(groups[group][index])
    group_similar_drafts(result)
    with args.out.open("x", encoding="utf8") as stream:
        for row in result:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Drafts: {len(result)}; groups: {len({r['group'] for r in result})}; training approved: 0")


if __name__ == "__main__":
    main()
