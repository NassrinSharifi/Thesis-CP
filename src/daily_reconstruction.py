"""Reconstruct minute schedules under C1–C12 from daily planning decisions."""

from __future__ import annotations

from collections import Counter, defaultdict

from ortools.sat.python import cp_model as cp

from .daily import _cohorts
from .case_test import CaseTestPlan
from .cranes import add_cranes
from .instance import DAY, Instance
from .inventory import add_inventory
from .model import BuiltModel, _assembly_order, _test_cuts, _work, build_model
from .schedule import Tables
from .warm_start import _match, match_shipments


def _endpoint_bands(inst: Instance, plan: dict[tuple, int], slack: int) -> dict:
    """Assign interchangeable histories to calendar bands for one repair attempt."""
    bands = {}
    cohorts = _cohorts(inst)
    for cohort, members in sorted(cohorts.items()):
        op = cohort[0]
        shift = inst.labour[op]
        starts, ends = [], []
        for day in range(inst.days):
            offset = day * DAY
            start = plan.get(("start", *cohort, day), 0)
            early = plan.get(("midnight_start", *cohort, day), 0)
            end = plan.get(("end", *cohort, day), 0)
            normal_open = max(shift["open_min"], int(day > 0))
            starts.extend([(offset, offset)] * early)
            starts.extend([(offset + normal_open, offset + shift["end_min"] - 1)] *
                          (start - early))
            ends.extend([(offset + shift["open_min"] + 1, offset + shift["end_min"])] * end)
        # Installations of one type in one group are interchangeable. Map weld
        # histories of that type to the earliest planned installations first.
        order = sorted(members, key=lambda mod: (bands.get((mod.id, "assembly"), (0,))[0],
                                                 mod.slice, mod.level, mod.id))
        for module, (a, b), (c, d) in zip(order, starts, ends, strict=True):
            radius = slack * DAY
            bands[module.id, op] = (max(0, a - radius), min(inst.horizon, b + radius),
                                    max(1, c - radius), min(inst.horizon, d + radius))
    return bands


def _fix_cut_quantities(built: BuiltModel, inst: Instance, plan: dict[tuple, int]) -> None:
    """Constrain the C5 cut-end histogram, keeping timing and carryover free."""
    model = built.model
    by_type = defaultdict(list)
    for kit in built.parts["plate_kits"].values():
        for plate, minute in kit:
            by_type[plate].append(minute)
    for plate, copies in by_type.items():
        targets = {day: plan.get(("cut", plate, day), 0) for day in range(inst.days)}
        targets = {day: qty for day, qty in targets.items() if qty}
        if sum(targets.values()) != len(copies):
            raise ValueError(f"Incorrect cut counts in daily plan for {plate}")
        counts = defaultdict(list)
        for minute in copies:
            flags = []
            for day in targets:
                lo, hi = day * DAY + 1, (day + 1) * DAY
                if len(targets) == 1:
                    model.add_linear_constraint(minute, lo, hi)
                    continue
                active = model.new_bool_var(f"{minute.name}_day_{day}")
                model.add_linear_constraint(minute, lo, hi).only_enforce_if(active)
                flags.append(active)
                counts[day].append(active)
            if flags:
                model.add_exactly_one(flags)
        for day, flags in counts.items():
            model.add(sum(flags) == targets[day])


def _arc_bounds(inst: Instance, route: str, source: int, target: int) -> tuple[int, int]:
    """Return the C11 bucket intersection on the loading minute."""
    data = inst.routes[route]
    transit = data["load_min"] + data["travel_min"] + data["unload_min"]
    lo = max(source * DAY + bool(source), target * DAY + bool(target) - transit)
    hi = min((source + 1) * DAY, (target + 1) * DAY - transit)
    return lo, hi


def _fix_cargo(built: BuiltModel, inst: Instance, plan: dict[tuple, int]) -> None:
    """Require the C7 cargo quantities by day arc and type, with free manifests."""
    model = built.model
    arcs = defaultdict(list)
    for key, quantity in plan.items():
        if key[0] == "cargo" and quantity:
            _, route, source, target, kind = key
            arcs[kind, route].append((source, target))
    counts = defaultdict(list)
    for module in inst.modules:
        factory, _, via, _, warehouse = built.parts["shipments"][module.id]
        for route, start, required in (("FS", factory, ~via), ("FW", factory, via),
                                       ("WS", warehouse, via)):
            choices = []
            for source, target in arcs[module.type, route] if start is not None else ():
                key = route, source, target, module.type
                flag = model.new_bool_var(f"{module.id}_{route}_{source}_{target}")
                lo, hi = _arc_bounds(inst, route, source, target)
                model.add_linear_constraint(start, lo, hi).only_enforce_if(flag)
                choices.append(flag)
                counts[key].append(flag)
            model.add(sum(choices) == required)
    for key, quantity in plan.items():
        if key[0] == "cargo" and quantity:
            model.add(sum(counts[key[1:]]) == quantity)
    trip_arcs = defaultdict(list)
    for key, quantity in plan.items():
        if key[0] == "trips" and quantity:
            _, route, source, target = key
            trip_arcs[route].append((source, target))
    trips = defaultdict(list)
    for (route, index), row in built.parts["trips"].items():
        choices = []
        for source, target in trip_arcs[route]:
            flag = model.new_bool_var(f"trip_{route}_{index}_{source}_{target}")
            lo, hi = _arc_bounds(inst, route, source, target)
            model.add_linear_constraint(row["start"], lo, hi).only_enforce_if(flag)
            choices.append(flag)
            trips[route, source, target].append(flag)
        model.add(sum(choices) == row["active"])
    for key, quantity in plan.items():
        if key[0] == "trips" and quantity:
            model.add(sum(trips[key[1:]]) == quantity)


def _fix_workforce(built: BuiltModel, plan: dict[tuple, int]) -> None:
    """Keep the workforce commitments of a daily plan."""
    for (op, day), (core, temp, _) in built.parts["staff"].items():
        if day == 0:
            built.model.add(core == plan["core", op])
        built.model.add(temp == plan.get(("temp", op, day), 0))


def build_reconstruction(
    inst: Instance, objective: str, plan: dict[tuple, int],
    *, finish_limit: int | None = None, strict: bool = True, slack_days: int = 0,
) -> BuiltModel:
    """Build a candidate minute problem with all physical C1–C12 constraints.

    The strict candidate fixes cut and cargo day-arc totals and workforce
    choices. Trip packing, precise timings, segment effort and crane assignment
    are solved anew. Repair may widen the endpoint bands and reopen choices.
    Neither candidate defines the scope of a global bound or conflict cut.
    """
    if slack_days < 0 or (strict and slack_days):
        raise ValueError("Only repair may widen the endpoint bands")
    bands = _endpoint_bands(inst, plan, slack_days)
    built = build_model(inst, objective, finish_limit=finish_limit, endpoint_bands=bands)
    if strict:
        _fix_cut_quantities(built, inst, plan)
        _fix_cargo(built, inst, plan)
        for key, contracted in built.parts["contracted"].items():
            built.model.add(contracted == plan.get(("contract", key), 0))
        _fix_workforce(built, plan)
    return built


def build_seed_repair(
    inst: Instance, objective: str, tables: Tables, finish_limit: int,
    *, slack_days: int,
) -> BuiltModel:
    """Retime C1–C4 and C9–C12 around an independently verified schedule.

    Cut and trip timings and manifests are fixed. Match same-type physical
    histories from the seed, so the two permutation networks are unnecessary.
    The repair may adjust workforce, crane choices, storage and work segments.
    """
    model = cp.CpModel()
    parts = {}
    cuts = [{"line": r["line"], "day": r["day"], "slot": r["slot"], "plate": r["plate"],
             "start": r["start_min"], "end": r["end_min"]} for r in tables["cuts"]]
    costs = _test_cuts(model, inst, parts, CaseTestPlan({}, cuts, {}, []))
    work = defaultdict(list)
    for row in tables["work"]:
        work[row["module"], row["operation"]].append(row)
    first = {key: min(r["start_min"] for r in rows) for key, rows in work.items()}
    last = {key: max(r["end_min"] for r in rows) for key, rows in work.items()}
    trips, loads, delivered, origins, weld_source = match_shipments(
        inst, tables, first, last,
    )
    kit_types = {module.id: [plate for plate, count in inst.bom[module.type].items()
                             for _ in range(count)] for module in inst.modules}
    matched = _match([(r["end"], r["plate"], j) for j, r in enumerate(cuts)], [
        (first[weld_source[mid], "weld"], plate, (mid, j))
        for mid, plates in kit_types.items() for j, plate in enumerate(plates)
    ])
    windows, kits, shipments = {}, {}, {}
    for module in inst.modules:
        mid = module.id
        upstream, inbound = trips[origins[mid][0]], trips[delivered[mid][0]]
        factory = model.new_constant(upstream["start_min"])
        site = model.new_constant(inbound["arrival_min"])
        via = inbound["route"] == "WS"
        warehouse_in = model.new_constant(upstream["arrival_min"]) if via else None
        warehouse_out = model.new_constant(inbound["start_min"]) if via else None
        shipments[mid] = factory, site, model.new_constant(int(via)), warehouse_in, warehouse_out
        releases = [cuts[matched[mid, j]]["end"] for j in range(len(kit_types[mid]))]
        kits[mid] = [(plate, model.new_constant(minute))
                     for plate, minute in zip(kit_types[mid], releases, strict=True)]
        windows[mid, "weld"] = max(releases), upstream["start_min"]
        lo = max(inbound["arrival_min"], (first[mid, "assembly"] // DAY - slack_days) * DAY)
        hi = min(finish_limit, ((last[mid, "assembly"] - 1) // DAY + 1 + slack_days) * DAY)
        windows[mid, "assembly"] = lo, hi
    parts.update(shipments=shipments, plate_kits=kits)
    trip_parts = {}
    for j, (trip_id, row) in enumerate(trips.items()):
        route = row["route"]
        trip_parts[route, j] = {
            "active": True, "start": model.new_constant(row["start_min"]),
            "arrival": model.new_constant(row["arrival_min"]),
            "end": model.new_constant(row["return_end_min"]),
            "counts": Counter(loads[trip_id]),
        }
        costs.append(inst.routes[route]["price"])
    parts.update(trips=trip_parts, first_delivery=model.new_constant(
        min(row["arrival_min"] for row in trips.values() if row["route"] != "FW")))

    finish = model.new_int_var(1, finish_limit, "makespan")
    costs.extend(_work(model, inst, parts, finish, None, windows))
    costs.extend(add_cranes(model, inst, parts))
    _assembly_order(model, inst, parts, finish)
    for location, volume in add_inventory(model, inst, parts).items():
        costs.append(volume * inst.storage[location]["holding"])
    cost = cp.LinearExpr.sum(costs)
    model.minimize(cost if objective == "cost" else finish)
    built = BuiltModel(model, parts, cost, finish)
    _hint_seed_repair(built, tables, weld_source)
    return built


def _hint_seed_repair(built: BuiltModel, tables: Tables, weld_source: dict) -> None:
    """Provide the physically verified starting work, staffing and crane choices."""
    model, parts = built.model, built.parts
    rows = {(r["module"], r["operation"], r["day"]): r for r in tables["work"]}
    for (mid, op, day), variables in parts["work"].items():
        row = rows.get((weld_source[mid] if op == "weld" else mid, op, day))
        model.add_hint(variables["active"], int(row is not None))
        if row is not None:
            for key in ("start", "end", "crew"):
                model.add_hint(variables[key], row[key if key == "crew" else f"{key}_min"])
    for row in tables["staff"]:
        core, temp, _ = parts["staff"][row["operation"], row["day"]]
        if not row["day"]:
            model.add_hint(core, row["core"])
        model.add_hint(temp, row["temporary"])
    for row in tables["crane_contracts"]:
        model.add_hint(parts["contracted"][row["crane"]], row["contracted"])
    placements = {(row["crane"], row["module"]) for row in tables["placements"]}
    for (crane, _, mid), (flag, _, _) in parts["placements"].items():
        model.add_hint(flag, int((crane, mid) in placements))
