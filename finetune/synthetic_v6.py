"""Generate V6-A synthetic-only training and validation corpora."""
import argparse
import hashlib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from finetune.generate_synthetic import cond, target
from finetune.schema import messages, validate_target

FAMILIES = (
    "turnover", "turnover_choice", "projects", "project_value", "experience",
    "qualification", "language", "team", "team_logic", "cert_choice",
    "insurance", "delivery", "response", "warranty", "location", "negative",
)
DOMAINS = (("data migration", "data_migration"), ("systems integration", "systems_integration"),
           ("platform hosting", "platform_hosting"), ("records management", "records_management"),
           ("application testing", "application_testing"), ("network operations", "network_operations"))
ROLES = (("service manager", "service_manager"), ("data architect", "data_architect"),
         ("test engineer", "test_engineer"), ("delivery manager", "delivery_manager"),
         ("platform engineer", "platform_engineer"), ("business analyst", "business_analyst"))


def make_clause(family, rng, style):
    domain, domain_id = rng.choice(DOMAINS)
    role, role_id = rng.choice(ROLES)
    years, count = rng.randint(2, 9), rng.randint(1, 8)
    amount = rng.randint(12, 480) * 12500
    currency = rng.choice(("EUR", "GBP", "USD"))
    money = f"{currency} {amount:,}"
    cert, alt = rng.sample(("ISO 9001", "ISO 27001", "ISO 22301", "ISO 20000-1"), 2)
    lang, level = rng.choice(("English", "French", "German")), rng.choice(("B2", "C1", "C2"))
    AND = lambda *args: {"op": "and", "args": list(args)}
    OR = lambda *args: {"op": "or", "args": list(args)}
    C = cond
    if family == "turnover":
        texts = (
            f"Financial capacity shall be demonstrated by average annual turnover of at least {money} over the previous {years} years.",
            f"Across the preceding {years} years, the bidder's yearly turnover must average {money} or more.",
            f"The bidder must report an annual turnover average of at least {money} for the last {years} years.",
            f"A minimum of {money} in average annual turnover over {years} years is required from the company.",
            f"To qualify, the company needs average annual turnover of {money} or more, calculated over {years} years.",
            f"Use the last {years} years to calculate the bidder's average annual turnover; it must reach {money}.")
        result = target("financial_turnover", "company", "mandatory", C("turnover_average", "ge", amount, currency=currency, window_years=years))
    elif family == "turnover_choice":
        texts = (
            f"The bidder must show turnover of at least {money} in the latest year or an annual average of at least {money} over {years} years.",
            f"Either an average of {money} over {years} years or latest-year turnover of {money} is required from the company.",
            f"Financial capacity requires latest-year turnover reaching {money}, unless the {years}-year annual average reaches {money}.",
            f"The company qualifies with at least {money} in the latest year, alternatively {money} average per year over {years} years.",
            f"One financial threshold must be met by the bidder: latest-year turnover of {money} or a {years}-year average of {money}.",
            f"An average yearly turnover of {money} for {years} years can replace the required latest-year turnover of {money}.")
        result = target("financial_turnover", "company", "mandatory", OR(C("turnover_average", "ge", amount, currency=currency, window_years=years), C("turnover_latest_year", "ge", amount, currency=currency)))
    elif family in ("projects", "project_value"):
        detail = f" in {domain} as lead contractor" if family == "projects" else f" worth at least {money} each"
        attrs = dict(window_years=years, domain=domain_id, leading_role=True) if family == "projects" else dict(window_years=years, min_contract_value=amount, currency=currency)
        texts = (
            f"The bidder shall have completed at least {count} projects{detail} during the last {years} years.",
            f"Evidence must cover {count} or more completed projects{detail} within the preceding {years} years.",
            f"Applicants need a minimum of {count} completed projects{detail} over {years} years.",
            f"In the past {years} years, the company must have delivered at least {count} projects{detail}.",
            f"To meet the experience threshold, the bidder needs {count} completed projects{detail} within {years} years.",
            f"Count only projects{detail} completed in the last {years} years; the bidder needs at least {count}.")
        result = target("past_projects", "company", "mandatory", C("similar_projects", "ge", count, **attrs))
    elif family == "experience":
        texts = (
            f"The {role} must have at least {years} years of experience in {domain}.",
            f"Experience in {domain} is required of the {role}, with a minimum of {years} years.",
            f"For the proposed {role}, the threshold is {years} years or more in {domain}.",
            f"Applicants shall demonstrate that their {role} has {years} years of experience in {domain} or more.",
            f"At least {years} years working in {domain} are required for the {role}.",
            f"The experience threshold for the {role} is {years} years in {domain}.")
        result = target("staff_experience", "staff", "mandatory", C("experience_years", "ge", years, role=role_id, domain=domain_id))
    elif family == "qualification":
        texts = (
            f"The {role} shall hold a master degree or have at least {years} years of experience.",
            f"For the {role}, either a master degree or {years} years of experience is required.",
            f"The {role} meets the requirement with a master degree or {years} or more years of experience.",
            f"A master degree may be replaced by at least {years} years of experience for the {role}.",
            f"One qualification suffices for the {role}: a master degree or a minimum of {years} years of experience.",
            f"The minimum qualification for the {role} can be met by a master degree; {years} years of experience also suffices.")
        result = target("staff_qualification", "staff", "mandatory", OR(C("degree_level", "ge", "master", role=role_id), C("experience_years", "ge", years, role=role_id)))
    elif family == "language":
        texts = (
            f"The {role} must demonstrate {lang} proficiency at {level} or above.",
            f"A minimum of {level} in {lang} is required for the {role}.",
            f"For the {role}, {lang} at level {level} is the minimum accepted.",
            f"The {role} shall speak {lang} at no less than level {level}.",
            f"The language threshold for the {role} is {level} in {lang}.",
            f"Assess {role} proficiency in {lang} against a minimum level of {level}.")
        result = target("staff_language", "staff", "mandatory", C("language_level", "ge", level, role=role_id, language=lang))
    elif family in ("team", "team_logic"):
        detail = f" with at least {years} years of experience" if family == "team_logic" else ""
        texts = (
            f"The team shall include at least {count} staff members in the {role} role{detail}.",
            f"Minimum staffing for the {role} is {count} people{detail}.",
            f"Provide {count} or more {role} staff members{detail}.",
            f"For the {role} role, at least {count} people{detail} are required.",
            f"The proposed team needs no fewer than {count} people for the {role} role{detail}.",
            f"Staffing the {role} role requires at least {count} people{detail}.")
        expr = C("staff_count", "ge", count, role=role_id)
        if family == "team_logic":
            expr = AND(expr, C("experience_years", "ge", years, role=role_id))
        result = target("team_composition", "staff", "mandatory", expr)
    elif family == "cert_choice":
        texts = (
            f"The company shall hold {cert} or {alt}.",
            f"Either {cert} or {alt} certification is required of the bidder.",
            f"The supplier meets the certification criterion with {cert} or {alt}.",
            f"For the company, one certificate is sufficient: {cert} or {alt}.",
            f"The bidder must provide evidence of {cert} or {alt}.",
            f"Of the two accepted certificates, {cert} and {alt}, the company must hold one.")
        result = target("certification", "company", "mandatory", OR(C("certifications", "contains", cert), C("certifications", "contains", alt)))
    elif family == "insurance":
        kind = rng.choice(("professional indemnity", "public liability"))
        texts = (
            f"The contractor shall maintain {kind} insurance of at least {money}.",
            f"Minimum {kind} insurance cover for the company is {money}.",
            f"The company must carry {kind} insurance of {money} or more.",
            f"Cover of no less than {money} is required for {kind} insurance.",
            f"The contractor's {kind} policy must cover at least {money}.",
            f"The insurance threshold for {kind} cover is {money} for the company.")
        result = target("insurance", "company", "mandatory", C("insurance_cover", "ge", amount, currency=currency, insurance_type=kind))
    elif family in ("delivery", "warranty", "response"):
        days, months, hours = rng.randint(7, 100), rng.randint(12, 60), rng.randint(1, 24)
        if family == "delivery":
            texts = (f"Delivery must occur within {days} days of the order.", f"The contract permits at most {days} days for delivery.", f"Goods shall arrive no later than {days} days after ordering.", f"The maximum delivery period is {days} days.", f"Allow no more than {days} days between order and delivery.", f"The supplier has a maximum of {days} days to deliver.")
            result = target("service_level", "contract", "mandatory", C("delivery_days", "le", days))
        elif family == "warranty":
            texts = (f"The product shall carry a warranty of at least {months} months.", f"A minimum warranty of {months} months is required for the product.", f"The supplied product must have {months} months of warranty or longer.", f"The warranty threshold for the product is {months} months.", f"Provide a product warranty lasting no less than {months} months.", f"For the product, {months} months is the minimum warranty period.")
            result = target("technical_specification", "product", "mandatory", C("warranty_months", "ge", months))
        else:
            priority = rng.choice(("high", "critical", "urgent"))
            texts = (f"For {priority} incidents, response time must not exceed {hours} hours.", f"The maximum response time for {priority} incidents is {hours} hours.", f"The service must respond to {priority} incidents within {hours} hours.", f"A response within {hours} hours is mandatory for {priority} incidents.", f"The response deadline for {priority} incidents is no more than {hours} hours.", f"For incidents classified as {priority}, the response limit is {hours} hours.")
            result = target("service_level", "contract", "mandatory", C("response_time_hours", "le", hours, priority=priority))
    elif family == "location":
        location = rng.choice(("EU", "EEA"))
        texts = (f"Contract data must be stored in the {location}.", f"The contractor shall store all contract data in the {location}.", f"Storage of contract data is restricted to the {location}.", f"The {location} is the required storage location for contract data.", f"All contract data storage shall take place in the {location}.", f"The contractor must keep contract data within the {location}.")
        result = target("data_protection", "contract", "mandatory", C("data_location", "eq", location))
    else:
        topic = rng.choice(("user workshops", "additional training", "optional demonstrations", "extra reporting"))
        texts = (f"Additional {topic} would be welcome but is not required.", f"The authority may request {topic}; the offer need not include it.", f"An offer may include {topic} at the supplier's discretion.", f"For {topic}, inclusion in the offer is optional.", f"The authority welcomes {topic} without making it mandatory.", f"Offering {topic} is discretionary and carries no requirement.")
        result = target("other", "contract", "optional", None)
    return texts[style], result


VALID_FAMILIES = {"project_value", "experience", "delivery", "response"}
SEED = 60218


def normalized(text):
    return re.sub(r"\W+", " ", text.casefold()).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(old_dir):
    old = [json.loads(line) for line in (old_dir / "train.jsonl").read_text(encoding="utf8").splitlines()]
    if len(old) != 2010 or any(r["metadata"].get("origin") not in
                              ("synthetic_template", "synthetic_handwritten") for r in old):
        raise ValueError("Expected 2010 synthetic training rows")
    rng = random.Random(SEED)
    # Round-robin sampling keeps historical families represented.
    buckets = defaultdict(list)
    for row in old:
        buckets[row["metadata"].get("family", "unknown")].append(row)
    for rows in buckets.values():
        rng.shuffle(rows)
    selected = []
    for index in range(max(map(len, buckets.values()))):
        for family in sorted(buckets):
            if index < len(buckets[family]) and len(selected) < 1250:
                row = buckets[family][index]
                row["metadata"]["v6_origin"] = "legacy_v4_train"
                selected.append(row)
    if len(selected) != 1250:
        raise ValueError("Insufficient historical rows")
    seen = {normalized(r["messages"][1]["content"]) for r in old}
    result = {"train": selected, "valid": []}
    for split, total in (("train", 1250), ("valid", 100)):
        families = [f for f in FAMILIES if (f in VALID_FAMILIES) == (split == "valid")]
        generated = []
        attempts = 0
        while len(generated) < total:
            attempts += 1
            if attempts > 100000:
                raise ValueError("Unable to generate enough unique clauses")
            family = families[attempts % len(families)]
            style = rng.randrange(4) if split == "train" else rng.randrange(4, 6)
            text, target_obj = make_clause(family, rng, style)
            key = normalized("Excerpt:\n" + text)
            if key in seen:
                continue
            errors = validate_target(target_obj)
            if errors:
                raise ValueError(errors)
            seen.add(key)
            index = len(generated)
            procedure = f"SYN-V6-{split.upper()}-{family}-{index // 25:03d}"
            generated.append(dict(messages=messages(text, target_obj), metadata=dict(
                origin="synthetic_v6_authored", v6_origin="new_v6", source_kind="synthetic",
                family=family, template=f"v6:{family}:{style}", version=6, seed=SEED,
                procedure=procedure, document=procedure + "-DOC", page=1)))
        result[split].extend(generated)
    for rows in result.values():
        rng.shuffle(rows)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    if args.out.resolve().is_relative_to(root):
        parser.error("Use a local output directory outside the repository")
    rows = build(args.old)
    args.out.mkdir(parents=True, exist_ok=False)
    manifest = dict(version=6, experiment="V6-A", seed=SEED,
                    old_train_sha256=digest(args.old / "train.jsonl"),
                    generator_sha256=digest(Path(__file__)),
                    origins={"legacy_v4_train": 1250, "new_v6": 1350}, splits={})
    for split, records in rows.items():
        path = args.out / f"{split}.jsonl"
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf8")
        manifest["splits"][split] = dict(count=len(records), sha256=digest(path))
    path = args.out / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    print("manifest_sha256", digest(path))


if __name__ == "__main__":
    main()
