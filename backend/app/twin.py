"""Read-only comparisons. Both sides use the same reviewed source catalogue."""
from .media import verify
from .rules import departments, dependency_plan, retrieve, screen
from .store import fail


def validate_assumptions(base, changes):
    if {"capacity", "capacity_unit"} & changes.keys():
        if not changes.get("capacity") or not changes.get("capacity_unit"):
            fail("capacity_quantity_and_unit_required", 422)
    if "turnover" in changes and base.get("period") and changes.get("period", base["period"]) != base["period"]:
        fail("turnover_period_mismatch", 422)
    if "additional_city" in changes and any(not k.startswith("additional_") for k in changes):
        fail("separate_primary_and_branch_changes", 422)
    if "additional_state" in changes and "additional_city" not in changes:
        fail("additional_city_required", 422)


def state(snapshot, changes=None):
    changes = changes or {}
    base = snapshot["facts"]
    facts = base | changes
    branch = "additional_city" in changes
    if branch:
        # Site-specific facts must be collected anew for an additional outlet.
        facts = {k: v for k, v in facts.items() if k not in {
            "address", "city", "state", "authority", "occupancy", "premises",
            "preparation", "capacity", "capacity_unit", "process", "discharge", "category"
        } and not k.startswith("additional_")}
        for key in ("city", "state", "address"):
            if "additional_" + key in changes:
                facts[key] = changes["additional_" + key]
    return {"version": snapshot["version"], "facts": facts, "changes": changes,
            "primary": base if branch else None}


def delta(left, right):
    return {k: [left.get(k), right.get(k)] for k in sorted(left.keys() | right.keys())
            if left.get(k) != right.get(k)}


def compare(left, right, docs):
    from .agents import form, audit
    from .portal_guides import attach_guides
    catalogue = {}

    def pinned(agent, facts, day):
        region = facts.get("state") or facts.get("city", "")
        key = (agent, region.casefold())
        if key not in catalogue:
            catalogue[key] = retrieve(agent, facts, day)
        return catalogue[key]

    def evaluate(side):
        facts = side["facts"]
        evidence = verify(facts, docs)
        draft = form({**side, "refs": {}}, evidence, {})
        gaps = list(draft["missing"])
        if not evidence["reused"]:
            gaps.append("premises evidence")
        if facts.get("occupancy") == "rented" and not any(x["kind"] == "rent" for x in evidence["reused"]):
            gaps.append("rent agreement")
        if "turnover" in facts and not facts.get("period"):
            gaps.append("financial year")
        checks = {a: screen(a, facts, lookup=pinned) for a in departments(facts)}
        review = audit(side, list(checks.values()), evidence, draft)
        return checks, {"draft": draft["fields"], "gaps": gaps, "evidence": evidence["reused"],
                        "audit": review,
                        "blocked": evidence["blocked"], "version": side["version"],
                        "primary": side["primary"], "assumptions": side["changes"]}

    a, before = evaluate(left)
    b, after = evaluate(right)
    f, alt = left["facts"], right["facts"]
    diff = delta(f, alt)
    dependencies = dependency_plan(diff)
    warnings = []
    if dependencies["cycle"]:
        warnings.append("Dependency cycle. Review before adoption.")
    if dependencies["unmapped"]:
        warnings.append("Incomplete mapping. All relevant checks were rerun.")
    if {"capacity", "capacity_unit"} & diff.keys():
        warnings.append("Capacity is recorded. No reviewed capacity threshold is available.")
    if "turnover" in diff and (not f.get("period") or f.get("period") != alt.get("period")):
        warnings.append("No matching confirmed financial year. Turnover impact remains unresolved.")
    changed = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    result = {
        "version": left["version"], "baseline": f, "scenario": alt, "changes": right["changes"],
        "new": sorted(b.keys() - a.keys()), "removed": sorted(a.keys() - b.keys()),
        "changed": changed, "unresolved": [k for k, v in b.items() if v["status"] == "unresolved"],
        "before": list(a.values()), "after": list(b.values()), "evidence": after["evidence"],
        "left": before, "right": after, "difference": diff,
        "draft_changes": delta(before["draft"], after["draft"]),
        "dependencies": dependencies, "warnings": warnings,
    }
    attach_guides(result["after"], alt, alt.get("activity", "business"), False)
    return result


def simulate(snapshot, changes, docs):
    validate_assumptions(snapshot["facts"], changes)
    return compare(state(snapshot), state(snapshot, changes), docs)
