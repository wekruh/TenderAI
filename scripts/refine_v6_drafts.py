"""Suggest additional explicit conditions without approving source drafts."""
import argparse
import json
import re
from pathlib import Path

from finetune.schema import validate_target

AMOUNT = r"(?:\d{1,3}(?:,\d{3})+|\d{1,3}(?:\.\d{3})+|\d{1,3}(?: \d{3})+|\d+)(?:[.,]\d{2})?"
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
COUNT = r"(?:\d+|one|two|three|four|five|six)"
TURNOVER = re.compile(
    rf"\bminimum (?:average annual|annual average) turnover of the tenderer shall be (?:of )?"
    rf"(?P<amount>{AMOUNT})\s*(?P<currency>EUR|GBP|USD)\b"
    rf"(?: during the last (?P<years>{COUNT}) (?:financial )?years)?", re.I)
PROJECTS = re.compile(
    rf"\b(?:the )?tenderer must (?:have|have completed) at least (?P<count>{COUNT}) "
    r"(?:similar|comparable) (?:projects|contracts)\b", re.I)
AVERAGE = re.compile(
    rf"\b(?:the )?(?:average annual|average yearly|annual average) turnover "
    rf"for the last (?P<years>{COUNT}) (?:financial )?years"
    rf"(?: for which accounts have been closed)? must be at least "
    rf"(?:(?P<currency1>EUR|GBP|USD)\s*(?P<amount1>{AMOUNT})|"
    rf"(?P<amount2>{AMOUNT})\s*(?P<currency2>EUR|GBP|USD))\b", re.I)
UNSAFE = re.compile(r"\b(?:or|unless|except|not|either|consortium|subcontractor|each lot|per lot)\b", re.I)


def count(value):
    return int(value) if value.isdigit() else WORDS[value.lower()]


def amount(value):
    # A final two-digit decimal is distinguished from three-digit groups.
    match = re.search(r"[.,](\d{2})$", value)
    if match:
        whole = re.sub(r"\D", "", value[:match.start()])
        return float(whole + "." + match[1])
    return int(re.sub(r"\D", "", value))


def propose(text):
    if UNSAFE.search(text):
        return None
    average = AVERAGE.search(text)
    match = TURNOVER.search(text)
    if average:
        expr = {"op": "ge", "field": "turnover_average",
                "value": amount(average["amount1"] or average["amount2"]),
                "currency": (average["currency1"] or average["currency2"]).upper(),
                "window_years": count(average["years"])}
        target = dict(type="financial_turnover", scope="company", mandatory="mandatory", expression=expr)
    elif match:
        expr = {"op": "ge", "field": "turnover_average",
                "value": amount(match["amount"]), "currency": match["currency"].upper()}
        if match["years"]:
            expr["window_years"] = count(match["years"])
        target = dict(type="financial_turnover", scope="company", mandatory="mandatory", expression=expr)
    else:
        match = PROJECTS.search(text)
        if not match:
            return None
        target = dict(type="past_projects", scope="company", mandatory="mandatory",
                      expression={"op": "ge", "field": "similar_projects", "value": count(match["count"])})
    return None if validate_target(target) else target


def check_source_support(text, target):
    """Independent lexical check of the proposed explicit numeric fields."""
    expr = target.get("expression") or {}
    if expr.get("field") == "turnover_average":
        values = re.findall(AMOUNT, text)
        return (any(amount(v) == expr.get("value") for v in values)
                and expr.get("currency", "") in text.upper())
    if expr.get("field") == "similar_projects":
        values = re.findall(rf"\b{COUNT}\b", text, re.I)
        return any(count(v.lower()) == expr.get("value") for v in values)
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.out.resolve().is_relative_to(root):
        parser.error("Output must remain outside the repository")
    rows = [json.loads(s) for s in args.input.read_text(encoding="utf8").splitlines() if s.strip()]
    changed = 0
    for row in rows:
        if row.get("review_status") != "unreviewed" or row.get("training_approved") is not False:
            raise ValueError("Only unreviewed, unapproved drafts accepted")
        if row["candidate"].get("expression") is not None:
            continue
        target = propose(row["excerpt"])
        if target and check_source_support(row["excerpt"], target):
            row["candidate"] = target
            row["draft_note"] = "Explicit pattern suggestion. Verify source context, scope, period and all conditions."
            changed += 1
    with args.out.open("x", encoding="utf8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Drafts {len(rows)}, additional structured suggestions {changed}, approved 0")


if __name__ == "__main__":
    main()
