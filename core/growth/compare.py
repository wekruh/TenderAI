"""Deterministic scenario comparisons over source-backed requirements."""

from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
import json
from typing import Any, Iterable, Mapping

from core.decision_engine.validated import assess_requirement
from core.decision_engine.source_groups import group_source_rows


def _opportunity_key(requirement: Mapping[str, Any]) -> tuple[str, str]:
    procedure_id = str(requirement.get("procedure_id") or "").strip()
    if not procedure_id:
        raise ValueError("Every examined requirement needs a procedure_id")
    lot_id = requirement.get("lot_id")
    return procedure_id, str(lot_id) if lot_id not in (None, "") else ""


def _items(value: Any) -> list[Any]:
    if isinstance(value, set):
        return sorted(value, key=lambda item: (type(item).__name__, repr(item)))
    if isinstance(value, (list, tuple)):
        return list(value)
    return [] if value is None else [value]


def _merge_facts(
    baseline: Mapping[str, Any],
    applied: Iterable[tuple[str, Mapping[str, Any]]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Merge scenario facts, preserving collection values and recording conflicts."""
    facts = deepcopy(dict(baseline))
    contributors: dict[str, list[tuple[str, Any]]] = {}
    for scenario_name, changes in applied:
        for field, incoming in changes.items():
            if not isinstance(incoming, Mapping):
                incoming = {"value": deepcopy(incoming)}
            else:
                incoming = deepcopy(dict(incoming))
            old = facts.get(field, {})
            old = deepcopy(dict(old)) if isinstance(old, Mapping) else {"value": old}
            old_value = old.get("value")
            new_value = incoming.get("value")
            if isinstance(old_value, (list, tuple, set)) or isinstance(new_value, (list, tuple, set)):
                values = []
                for value in [*_items(old_value), *_items(new_value)]:
                    if value not in values:
                        values.append(deepcopy(value))
                old["value"] = values
                old.update({key: value for key, value in incoming.items() if key != "value"})
            else:
                old.update(incoming)
            names = old.get("scenario_names", [])
            old["hypothetical"] = True
            old["scenario_names"] = list(dict.fromkeys([*names, scenario_name]))
            facts[field] = old
            contributors.setdefault(str(field), []).append((scenario_name, deepcopy(new_value)))

    conflicts = []
    for field, values in contributors.items():
        scalar_values = [(name, value) for name, value in values if not isinstance(value, (list, tuple, set))]
        distinct = []
        for _, value in scalar_values:
            if value not in distinct:
                distinct.append(value)
        if len(distinct) > 1:
            conflicts.append({"field": field, "scenario_names": [name for name, _ in scalar_values],
                              "values": [value for _, value in scalar_values]})
            facts[field]["value"] = None
    return facts, conflicts


def _expression_fields(expression):
    if not isinstance(expression, Mapping):
        return set()
    fields = {expression["field"]} if expression.get("field") else set()
    children = expression.get("args")
    for child in children if isinstance(children, (list, tuple)) else []:
        fields.update(_expression_fields(child))
    return fields


def compare_growth(
    requirements: Iterable[Mapping[str, Any]],
    baseline_facts: Mapping[str, Any],
    scenarios: Iterable[Mapping[str, Any]],
    *,
    as_of: str | None = None,
) -> dict[str, Any]:
    """Compare baseline, each individual scenario, and all scenarios together.

    Requirements must be source backed and associated with a procedure. Repeated
    notices/documents collapse into one procedure+lot opportunity. Requirement IDs
    are counted once per opportunity; duplicate IDs resolve deterministically to
    the lexicographically first serialized representation.
    """
    grouped: dict[tuple[str, str], dict[str, dict[str, Any]]] = {}
    for raw in group_source_rows(requirements):
        item = dict(raw)
        key = _opportunity_key(item)
        req_id = str(item.get("id") or "")
        if not req_id:
            raise ValueError("Every examined requirement needs an id")
        bucket = grouped.setdefault(key, {})
        current = bucket.get(req_id)
        serialized = json.dumps(item, sort_keys=True, ensure_ascii=False, default=str)
        current_serialized = json.dumps(current, sort_keys=True, ensure_ascii=False, default=str) if current is not None else None
        if current is None or serialized < current_serialized:
            bucket[req_id] = item

    ordered_scenarios: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for scenario in scenarios:
        name = str(scenario.get("name") or "").strip()
        if not name:
            raise ValueError("Every scenario needs a name")
        if name in ("Baseline", "Combined scenario") or name in ordered_scenarios:
            raise ValueError(f"Duplicate or reserved scenario name: {name}")
        changes = scenario.get("changes", {})
        if not isinstance(changes, Mapping):
            raise ValueError(f"Scenario {name!r} changes must be an object")
        ordered_scenarios[name] = {"changes": dict(changes), "id": scenario.get("id")}

    opportunity_keys = sorted(grouped)
    labels = ["Baseline", *ordered_scenarios]
    if ordered_scenarios:
        labels.append("Combined scenario")

    results: dict[str, dict[str, Any]] = {}
    for label in labels:
        if label == "Baseline":
            facts = deepcopy(dict(baseline_facts))
            conflicts = []
        elif label == "Combined scenario":
            facts, conflicts = _merge_facts(baseline_facts, ((name, item["changes"]) for name, item in ordered_scenarios.items()))
        else:
            facts, conflicts = _merge_facts(baseline_facts, [(label, ordered_scenarios[label]["changes"])])

        opportunities = []
        for procedure_id, lot_id in opportunity_keys:
            examined = []
            for req_id, req in sorted(grouped[(procedure_id, lot_id)].items()):
                evaluated = assess_requirement(req, facts, as_of=as_of)
                expression = req.get("expression")
                used_facts = [facts[field] for field in sorted(_expression_fields(expression))
                              if isinstance(facts.get(field), Mapping)]
                hypothetical = any(fact.get("hypothetical") for fact in used_facts)
                scenario_names = list(dict.fromkeys(name for fact in used_facts for name in fact.get("scenario_names", [])))
                examined.append({
                    "id": req_id,
                    "text": req.get("original_text"),
                    "status": evaluated["status"],
                    "provisional": evaluated["provisional"],
                    "reason": evaluated["reason"],
                    "preview_status": evaluated.get("preview_status"),
                    "hypothetical": hypothetical,
                    "scenario_names": scenario_names,
                    "provenance": {
                        "document_id": req.get("document_id"),
                        "document": req.get("document_name") or req.get("source_url") or req.get("document_id"),
                        "page": req.get("page"),
                        "version": req.get("version"),
                        "review_status": req.get("verification_status") or "unknown",
                        "source_row_ids": req.get("source_row_ids", [req_id]),
                    },
                })
            statuses = [criterion["status"] for criterion in examined]
            opportunities.append({
                "procedure_id": procedure_id,
                "lot_id": lot_id or None,
                "requirements": examined,
                "counts": {state: statuses.count(state) for state in ("satisfied", "not_satisfied", "unknown", "not_applicable")},
                "all_examined_satisfied": any(state == "satisfied" for state in statuses)
                and all(state in ("satisfied", "not_applicable") for state in statuses),
            })
        results[label] = {"opportunities": opportunities, "opportunity_count": len(opportunities)}
        if label == "Combined scenario":
            results[label]["conflicts"] = conflicts

    baseline = { (o["procedure_id"], o["lot_id"] or ""): o for o in results["Baseline"]["opportunities"] }
    deltas = {}
    for label in labels[1:]:
        current = {(o["procedure_id"], o["lot_id"] or ""): o for o in results[label]["opportunities"]}
        moved_to_all_satisfied = []
        criteria_newly_met, criteria_still_unmet, criteria_still_unknown = [], [], []
        for key in opportunity_keys:
            before = baseline[key]
            after = current[key]
            if after["all_examined_satisfied"] and not before["all_examined_satisfied"]:
                moved_to_all_satisfied.append({"procedure_id": key[0], "lot_id": key[1] or None})
            before_req = {r["id"]: r for r in before["requirements"]}
            for criterion in after["requirements"]:
                old_status = before_req[criterion["id"]]["status"]
                item = {"procedure_id": key[0], "lot_id": key[1] or None, **criterion, "baseline_status": old_status}
                if criterion["status"] == "satisfied" and old_status != "satisfied":
                    criteria_newly_met.append(item)
                elif criterion["status"] == "not_satisfied":
                    criteria_still_unmet.append(item)
                elif criterion["status"] == "unknown":
                    criteria_still_unknown.append(item)
        deltas[label] = {
            "opportunities_moved_to_all_examined_satisfied": moved_to_all_satisfied,
            "criteria_newly_met": criteria_newly_met,
            "criteria_still_unmet": criteria_still_unmet,
            "criteria_still_unknown": criteria_still_unknown,
        }
    return {"results": results, "deltas": deltas}
