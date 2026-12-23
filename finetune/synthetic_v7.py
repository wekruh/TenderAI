"""Create bounded synthetic contrast sets. No real documents are used."""
import argparse
import json
import random
import re
from pathlib import Path

from finetune.schema import messages, validate_target

COUNTS = {"numeric": 100, "logic": 100, "time": 100, "conditional": 75,
          "negative": 100, "scope": 75, "financial": 75, "table_prose": 75}
ROLES = ("delivery manager", "security analyst", "data architect", "test lead",
         "service manager", "platform engineer")
DOMAINS = ("cloud migration", "records digitisation", "network monitoring",
           "software testing", "database integration", "service transition")


def condition(field, op, value, **attrs):
    return dict(op=op, field=field, value=value, **attrs)


def target(kind, scope, expression, mandatory="mandatory"):
    return dict(type=kind, scope=scope, mandatory=mandatory, expression=expression)


def render_group(family, rng, style):
    """Return paired or triplet source/target variants from one specification."""
    n = rng.randint(2, 12)
    years = rng.randint(2, 7)
    amount = rng.randint(30, 950) * 1000
    currency = rng.choice(("EUR", "GBP", "USD"))
    role = rng.choice(ROLES)
    role_id = role.replace(" ", "_")
    domain = rng.choice(DOMAINS)
    domain_id = domain.replace(" ", "_")
    a, b = rng.sample(("ISO 9001", "ISO 27001", "ISO 22301", "ISO 20000-1"), 2)
    money = f"{currency} {amount:,}"
    c = condition
    if family == "numeric":
        variants = []
        for wording, op in ((f"at least {n}", "ge"), (f"more than {n}", "gt")):
            text = (f"The supplier must have completed {wording} contracts in {domain}."
                    if style % 2 == 0 else
                    f"For {domain}, the bidder needs {wording} completed similar contracts.")
            variants.append((text, target("past_projects", "company",
                                         c("similar_projects", op, n, domain=domain_id))))
        return variants
    if family == "logic":
        return [((f"The company must hold {a} {join} {b} for the {domain} service."
                  if style % 2 == 0 else
                  f"For {domain}, holding {a} {join} {b} is mandatory for the supplier."),
                 target("certification", "company", {"op": op, "args": [
                     c("certifications", "contains", a), c("certifications", "contains", b)]}))
                for join, op in (("and", "and"), ("or", "or"))]
    if family == "time":
        return [((f"The bidder must have completed at least {n} similar projects in {domain} "
                  f"within the last {window} years." if style % 2 == 0 else
                  f"Count only {domain} projects completed within the past {window} years. "
                  f"The bidder needs at least {n} such projects."),
                 target("past_projects", "company",
                        c("similar_projects", "ge", n, domain=domain_id, window_years=window)))
                for window in (years + 3, years + 6)]
    if family == "conditional":
        variants = []
        for wording, op in (
            (f"must hold {a} unless it holds {b}", "or"),
            (f"must hold both {a} and {b}", "and"),
            (f"must hold either {a} or {b}", "or")):
            variants.append((f"For {domain}, the bidder {wording}.",
                target("certification", "company", {"op": op, "args": [
                    c("certifications", "contains", a), c("certifications", "contains", b)]})))
        return variants
    if family == "negative":
        reference = rng.randint(1000, 99999)
        return [(f"For the {domain} contract reference {reference}, a signed exclusion declaration is "
                 f"{'required' if required else 'not required'}.",
                 target("legal_status" if required else "other", "company" if required else "contract",
                        c("exclusion_declaration", "eq", True) if required else None,
                        "mandatory" if required else "optional"))
                for required in (True, False)]
    if family == "scope":
        return [((f"For Lot {lot} only, the bidder must have completed at least {count} "
                  f"similar {domain} projects." if style % 2 == 0 else
                  f"For Lot {lot} only, the minimum is {count} completed projects in {domain}."),
                 target("past_projects", "company", c("similar_projects", "ge", count, domain=domain_id)))
                for lot, count in ((1, n), (2, n + 1), (3, n + 2))]
    if family == "financial":
        return [
            (f"The bidder must report average annual turnover of at least {money} "
             f"over the last {years} years for {domain}.",
             target("financial_turnover", "company",
                    c("specific_turnover_average", "ge", amount, currency=currency,
                      window_years=years, domain=domain_id))),
            (f"The bidder must report average annual turnover of at least {money} "
             f"over the last {years} years.",
             target("financial_turnover", "company",
                    c("turnover_average", "ge", amount, currency=currency, window_years=years))),
            (f"The bidder must report turnover of at least {money} in the latest financial year.",
             target("financial_turnover", "company",
                    c("turnover_latest_year", "ge", amount, currency=currency)))]
    if family == "table_prose":
        return [(f"Capacity schedule | {domain} | Measure: completed contracts | "
                 f"Minimum: {n} | Reference period: {window} years. "
                 "The bidder must meet the stated minimum for this service. "
                 "The figures in the administrative column describe submission formatting only.",
                 target("past_projects", "company",
                        c("similar_projects", "ge", n, domain=domain_id, window_years=window)))
                for window in (years, years + 2, years + 4)]
    raise ValueError(family)


def build():
    rng = random.Random(70218)
    rows = []
    seen = set()
    for family, total in COUNTS.items():
        index = 0
        while index < total:
            style = rng.randrange(4)
            variants = render_group(family, rng, style)
            if index + len(variants) > total:
                raise ValueError("Contrast group does not fit family count")
            if any(validate_target(t) for _, t in variants):
                raise ValueError("Invalid target")
            texts = [text for text, _ in variants]
            keys = [re.sub(r"\W+", " ", text.casefold()).strip() for text in texts]
            if len(set(keys)) != len(keys) or any(k in seen for k in keys):
                continue
            seen.update(keys)
            group = f"SYN-V7-{family}-{index:04d}"
            for text, t in variants:
                lot = re.search(r"For Lot (\d+) only", text)
                rows.append({"messages": messages(text, t), "metadata": {
                    "origin": "synthetic_v7_authored", "source_kind": "synthetic",
                    "family": family, "template": f"v7:{family}:{style % 2}",
                    "procedure": group, "document": group + "-DOC", "page": 1,
                    "lot": lot[1] if lot else None, "contrast_id": group, "version": 7}})
            index += len(variants)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Store synthetic data outside the repository")
    rows = build()
    with args.out.open("x", encoding="utf8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"Generated {len(rows)} synthetic rows")


if __name__ == "__main__":
    main()
