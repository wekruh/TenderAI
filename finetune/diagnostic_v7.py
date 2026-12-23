"""Author a separate synthetic diagnostic set. Never use it for training."""
import argparse
import hashlib
import json
from pathlib import Path

from finetune.schema import messages, validate_target


def leaf(field, op, value, **attrs):
    return dict(field=field, op=op, value=value, **attrs)


def result(kind, scope, expr, mandatory="mandatory"):
    return dict(type=kind, scope=scope, mandatory=mandatory, expression=expr)


def build():
    rows = []

    def pair(family, index, entries):
        group = f"DIAG-V7-{family}-{index}"
        for text, target, lot in entries:
            if validate_target(target):
                raise ValueError("Invalid diagnostic target")
            rows.append(dict(messages=messages(text, target), metadata=dict(
                origin="synthetic_v7_diagnostic", source_kind="synthetic",
                split="diagnostic_holdout", family=family, procedure=group,
                document=group + "-DOC", page=1, lot=lot, contrast_id=group)))

    for i, (n, domain) in enumerate(((4, "rail inspection"), (6, "clinical logistics"),
                                      (9, "archive preservation"))):
        d = domain.replace(" ", "_")
        pair("numeric", i, [
            (f"Evidence for {n} or more completed {domain} assignments is required.",
             result("past_projects", "company", leaf("similar_projects", "ge", n, domain=d)), None),
            (f"Evidence for exactly {n} {domain} assignments is insufficient. A higher count is required.",
             result("past_projects", "company", leaf("similar_projects", "gt", n, domain=d)), None)])
    for i, (a, b) in enumerate((("ISO 14001", "ISO 50001"), ("ISO 45001", "ISO 9001"),
                                ("ISO 27001", "ISO 22301"))):
        pair("logic", i, [
            (f"Neither certificate may be omitted: {a}; {b}.",
             result("certification", "company", dict(op="and", args=[
                 leaf("certifications", "contains", a), leaf("certifications", "contains", b)])), None),
            (f"One certificate suffices from this list: {a}; {b}.",
             result("certification", "company", dict(op="or", args=[
                 leaf("certifications", "contains", a), leaf("certifications", "contains", b)])), None)])
    for i, (n, years, domain) in enumerate(((3, 4, "signal testing"), (5, 6, "water surveying"),
                                           (7, 8, "asset tagging"))):
        d = domain.replace(" ", "_")
        pair("time", i, [
            (f"The look-back period is {years} years. Within it, {n} {domain} completions are required.",
             result("past_projects", "company", leaf("similar_projects", "ge", n,
                    domain=d, window_years=years)), None),
            (f"Extend the {domain} look-back period to {years + 2} years; the required count remains {n}.",
             result("past_projects", "company", leaf("similar_projects", "ge", n,
                    domain=d, window_years=years + 2)), None)])
    for i, (a, b) in enumerate((("ISO 14001", "ISO 45001"), ("ISO 50001", "ISO 9001"),
                                ("ISO 22301", "ISO 27001"))):
        pair("conditional", i, [
            (f"An exception to the {a} requirement applies when {b} is held.",
             result("certification", "company", dict(op="or", args=[
                 leaf("certifications", "contains", a), leaf("certifications", "contains", b)])), None),
            (f"An exception to the {a} requirement applies only if {b} is also held; both are required.",
             result("certification", "company", dict(op="and", args=[
                 leaf("certifications", "contains", a), leaf("certifications", "contains", b)])), None)])
    for i, item in enumerate(("exclusion declaration", "declaration of exclusion", "signed exclusion declaration")):
        pair("negative", i, [
            (f"Submission is complete only if the exclusion declaration is enclosed ({item}).",
             result("legal_status", "company", leaf("exclusion_declaration", "eq", True)), None),
            (f"The {item} is requested for information only. Omission has no effect on admission.",
             result("other", "contract", None, "optional"), None)])
    for i, (n, domain) in enumerate(((2, "bridge inspection"), (5, "fuel analysis"), (8, "mapping services"))):
        d = domain.replace(" ", "_")
        pair("scope", i, [
            (f"Lot A: at least {n} completed {domain} assignments are required. Other lots are excluded.",
             result("past_projects", "company", leaf("similar_projects", "ge", n, domain=d)), "A"),
            (f"Lot B: at least {n + 1} completed {domain} assignments are required. Other lots are excluded.",
             result("past_projects", "company", leaf("similar_projects", "ge", n + 1, domain=d)), "B")])
    for i, (amount, currency, years) in enumerate(((420000, "EUR", 4), (760000, "GBP", 3),
                                                  (920000, "USD", 5))):
        pair("financial", i, [
            (f"Across the preceding {years} financial years the average turnover must reach {currency} {amount}.",
             result("financial_turnover", "company", leaf("turnover_average", "ge", amount,
                    currency=currency, window_years=years)), None),
            (f"For the most recent financial year alone, turnover must reach {currency} {amount}.",
             result("financial_turnover", "company", leaf("turnover_latest_year", "ge", amount,
                    currency=currency)), None)])
    for i, (n, years, domain) in enumerate(((4, 3, "vessel servicing"), (6, 5, "sensor calibration"),
                                            (8, 7, "parcel handling"))):
        d = domain.replace(" ", "_")
        pair("table_prose", i, [
            (f"Experience schedule. Service = {domain}; period = {years} years; completed = {n} minimum. "
             "The page count is for filing purposes.",
             result("past_projects", "company", leaf("similar_projects", "ge", n,
                    domain=d, window_years=years)), None),
            (f"Experience schedule. Service = {domain}; period = {years} years; completed = {n} maximum. "
             "The page count is for filing purposes.",
             result("past_projects", "company", leaf("similar_projects", "le", n,
                    domain=d, window_years=years)), None)])
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Store diagnostic data outside the repository")
    content = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in build()).encode("utf8")
    with args.out.open("xb") as f:
        f.write(content)
    print(f"Rows {len(build())}; SHA256 {hashlib.sha256(content).hexdigest()}")


if __name__ == "__main__":
    main()
