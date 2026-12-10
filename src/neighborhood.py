"""Seeded, timing-only neighborhoods of the full model (C1–C12)."""

from __future__ import annotations

from collections import defaultdict

from ortools.sat.python import cp_model as cp

from .instance import DAY, Instance
from .model import BuiltModel
from .work_windows import assembly_groups


def restrict_to_tail(
    built: BuiltModel, instance: Instance, level_count: int, lookback_days: int,
) -> dict:
    """Fix decisions outside the most recently completed slice-levels.

    The complete feasible hint is the reference schedule. Within the selected
    neighborhood, retime work, cutting and exclusively owned trips. Preserve
    resource and stock constraints, route manifests and cut order.
    """
    if level_count < 1 or lookback_days < 0:
        raise ValueError("The neighborhood needs a positive level count and a nonnegative lookback")
    model, parts = built.model, built.parts
    hint = model.proto.solution_hint
    values = dict(zip(hint.vars, hint.values, strict=True))
    if len(values) != len(model.proto.variables):
        raise ValueError("Neighborhood search requires a complete verified hint")

    def value(var: cp.IntVar) -> int:
        """Read the reference value for a model variable."""
        return values[var.index]

    fixed = set()

    def fix(var: cp.IntVar) -> None:
        """Replace a decision domain with its verified reference value."""
        if var.index not in fixed:
            domain = var.proto.domain
            domain.clear()
            domain.extend((value(var), value(var)))
            fixed.add(var.index)

    groups = assembly_groups(instance)
    last = parts["endpoints"]
    ordered = sorted(groups, key=lambda key: (
        max(value(last[m.id, "assembly"][1]) for m in groups[key]), key,
    ))
    selected_groups = ordered[-level_count:]
    selected = {m.id for key in selected_groups for m in groups[key]}
    first_day = min(
        day for (mid, _, day), row in parts["work"].items()
        if mid in selected and value(row["active"])
    )
    first_day = max(0, first_day - lookback_days)
    start_min = first_day * DAY
    movable_segments = 0
    for (mid, _, day), row in parts["work"].items():
        if mid in selected and day >= first_day:
            movable_segments += 1
            continue
        for field in ("active", "start", "end", "crew"):
            fix(row[field])
    for (_, day), (core, temporary, _) in parts["staff"].items():
        fix(core)
        if day < first_day:
            fix(temporary)
    for flag in parts["contracted"].values():
        fix(flag)
    for (_, _, module), (flag, _, _) in parts["placements"].items():
        if module not in selected:
            fix(flag)

    movable_cuts = 0
    for row in parts["cutting_sequence"]:
        fix(row["line"])
        fix(row["plate"])
        if value(row["start"]) >= start_min:
            model.add(row["start"] >= start_min)
            movable_cuts += 1
        else:
            fix(row["start"])
    for flag in parts.get("plate_switches", {}).values():
        fix(flag)
    for shipment in parts["shipments"].values():
        fix(shipment[2])

    owners = defaultdict(set)
    for route, assignments in parts["shipment_assignments"].items():
        for mid, var in assignments.items():
            fix(var)
            owners[route, value(var)].add(mid)
    for switches in parts["route_switches"].values():
        for flag in switches.values():
            fix(flag)
    movable_trips = 0
    for (route, _), row in parts["trips"].items():
        for name in ("active", "carries", "group", "volume"):
            fix(row[name])
        cargo = owners[route, value(row["group"])]
        if (value(row["carries"]) and cargo and cargo <= selected
                and value(row["start"]) >= start_min):
            model.add(row["start"] >= start_min)
            movable_trips += value(row["active"])
        else:
            fix(row["start"])

    seed_finish = value(built.finish)
    model.add(built.finish <= seed_finish)
    return {"slice_levels": [list(key) for key in selected_groups],
            "selected_modules": len(selected), "first_movable_day": first_day,
            "seed_completion_min": seed_finish,
            "movable_work_segments": movable_segments, "movable_cuts": movable_cuts,
            "movable_trips": movable_trips, "fixed_variables": len(fixed)}
