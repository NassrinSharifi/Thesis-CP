"""Extract and independently check the schedule under C1–C12 and Obj.1–2."""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any

from ortools.sat.python import cp_model as cp

from .instance import DAY, ROUTES, Instance
from .model import BuiltModel


Tables = dict[str, list[dict[str, Any]]]


def extract(
    instance: Instance, built: BuiltModel, solver: cp.CpSolver | cp.CpSolverSolutionCallback,
) -> Tables:
    """Extract active decisions into stable timetable records (C1–C9)."""
    parts = built.parts
    result: Tables = {table: [] for table in (
        "modules", "cuts", "work", "staff", "crane_contracts",
        "placements", "trips", "cargo",
    )}
    for m in instance.modules:
        result["modules"].append(
            {"module": m.id, "type": m.type, "slice": m.slice, "level": m.level,
             "band": m.band, "volume_vu": instance.module_volume[m.type]})
    for (line, day, slot), row in parts.get("cuts", {}).items():
        if solver.value(row["active"]):
            plate = next(p for p, flag in row["plates"].items() if solver.value(flag))
            result["cuts"].append(
                {"line": line, "day": day, "slot": slot, "plate": plate,
                 "start_min": solver.value(row["start"]), "end_min": solver.value(row["end"])})
    cut_slots = Counter()
    for row in parts.get("cutting_sequence", ()):
        line = parts["cutting_lines"][solver.value(row["line"])]
        plate = parts["cutting_types"][solver.value(row["plate"])]
        day = solver.value(row["day"])
        result["cuts"].append(
            {"line": line, "day": day, "slot": cut_slots[line, day], "plate": plate,
             "start_min": solver.value(row["start"]), "end_min": solver.value(row["end"])})
        cut_slots[line, day] += 1
    for (module, operation, day), row in parts["work"].items():
        if solver.value(row["active"]):
            result["work"].append(
                {"module": module, "operation": operation, "day": day,
                 "start_min": solver.value(row["start"]), "end_min": solver.value(row["end"]),
                 "crew": solver.value(row["crew"])})
    for (operation, day), (core, temp, _) in parts["staff"].items():
        result["staff"].append(
            {"operation": operation, "day": day, "core": solver.value(core),
             "temporary": solver.value(temp)})
    for crane, active in parts["contracted"].items():
        result["crane_contracts"].append(
            {"crane": crane, "contracted": solver.value(active)})
    for (crane, day, module), (active, start, duration) in parts["placements"].items():
        if solver.value(active):
            start_min = solver.value(start)
            if day is None:
                day = start_min // DAY
            result["placements"].append(
                {"crane": crane, "module": module, "day": day, "start_min": start_min,
                 "end_min": start_min + duration})
    types = {m.id: m.type for m in instance.modules}
    assigned = defaultdict(Counter)
    for route, modules in parts.get("shipment_assignments", {}).items():
        for module, index in modules.items():
            assigned[route, solver.value(index)][types[module]] += 1
    for (route, index), row in parts.get("trips", {}).items():
        if solver.value(row["active"]):
            trip = f"{route}-{index + 1}"
            start, arrival = solver.value(row["start"]), solver.value(row["arrival"])
            data = instance.routes[route]
            result["trips"].append(
                {"trip": trip, "route": route, "start_min": start,
                 "load_end_min": start + data["load_min"],
                 "unload_start_min": arrival - data["unload_min"], "arrival_min": arrival,
                 "return_end_min": solver.value(row["end"])})
            loads = ({kind: solver.value(count) for kind, count in row["counts"].items()}
                     if "counts" in row else assigned[route, index])
            for kind, quantity in loads.items():
                if quantity:
                    result["cargo"].append(
                        {"trip": trip, "type": kind, "quantity": quantity,
                         "volume_vu": instance.module_volume[kind] * quantity})
    return result


def _late(start: int, end: int, close: int) -> int:
    return max(0, end - max(start, close))


def _sweep(intervals: list[tuple[int, int, int]]) -> list[tuple[int, int]]:
    changes = Counter()
    for start, end, amount in intervals:
        changes[start] += amount
        changes[end] -= amount
    usage = 0
    profile = []
    for minute, delta in sorted(changes.items()):
        usage += delta
        profile.append((minute, usage))
    return profile


def verify(
    instance: Instance, tables: Tables, solver_cost: int | None, solver_finish: int,
    solver_delivery: int | None, *, assembly_releases: dict[str, int] | None = None,
) -> dict:
    """Replay the extracted schedule and reconcile C1–C12 and both objectives.

    The checker computes timing, events and charges from the input and active
    schedule records, independently of CP-SAT constraint and event expressions.
    """
    errors = []
    derived: Tables = {name: [] for name in (
        "inventory_events", "inventory_profile", "midnight_stock", "costs",
        "resource_profile",
    )}
    events = derived["inventory_events"]
    costs = derived["costs"]
    capacity_checks = {}
    pools = defaultdict(list)

    def require(condition: bool, message: str) -> None:
        if not condition:
            errors.append(message)

    def event(balance: str, key: str, time: int, delta: int, source: str) -> None:
        events.append({"balance": balance, "key": key, "minute": time,
                       "change": delta, "source": source})

    def cost(category: str, resource: str, amount: int, day: int | None = None) -> None:
        costs.append({"category": category, "resource": resource, "day": day,
                      "cost_cu": amount})

    def equipment(
        kind: str, key: str, day: int, start: int, end: int, tariff: dict, shift: dict,
    ) -> None:
        offset = day * DAY
        require(offset + shift["open_min"] <= start < end <= offset + shift["end_min"],
                f"{kind} {key} outside shift at {start}")
        pool = kind, key, day
        pools[pool].append((start, end, 1))
        capacity_checks[pool] = 1
        cost(f"{kind}_operating", key, tariff["operating"] * (end - start), day)
        overtime = _late(start, end, offset + shift["regular_end_min"])
        cost(f"{kind}_overtime", key, tariff["overtime"] * overtime, day)

    settings, last_cut = {}, {}
    counts = Counter()
    for row in sorted(tables["cuts"], key=lambda r: (r["line"], r["day"], r["slot"])):
        line, day, plate = row["line"], row["day"], row["plate"]
        start, end = row["start_min"], row["end_min"]
        prior = settings.get(line)
        setup = (instance.cutting["initial_setup_min"] if prior is None else
                 instance.cutting["changeover_min"] if prior != plate else 0)
        require(end - start == instance.cutting["cut_min"] + setup,
                f"Incorrect cutting or setup duration on {line} at {start}")
        require(start >= last_cut.get(line, 0), f"Cutting order on {line} at {start}")
        settings[line], last_cut[line] = plate, end
        counts[plate] += 1
        equipment("line", line, day, start, end, instance.lines[line], instance.cutting)
        event("plate", plate, end, 1, line)
        event("volume", "F", end, instance.plate_volume[plate], line)
    if assembly_releases is None:
        require(counts == Counter(instance.plate_demand), "Cut count differs from plate demand")

    staff = {(r["operation"], r["day"]): r for r in tables["staff"]}
    grouped = defaultdict(list)
    for row in tables["work"]:
        module, operation, day = row["module"], row["operation"], row["day"]
        start, end, crew = row["start_min"], row["end_min"], row["crew"]
        grouped[module, operation].append(row)
        tariff = instance.labour[operation]
        offset = day * DAY
        require(offset + tariff["open_min"] <= start < end <= offset + tariff["end_min"],
                f"Work interval outside shift for {module}/{operation} at {start}")
        pool = "labour", operation, day
        pools[pool].append((start, end, crew))
        capacity_checks[pool] = staff[operation, day]["core"] + staff[operation, day]["temporary"]
        overtime = crew * _late(start, end, offset + tariff["regular_end_min"])
        cost("labour_overtime", operation, tariff["overtime"] * overtime, day)

    boundaries, levels = {}, defaultdict(list)
    for module in instance.modules:
        band = instance.bands[module.band]
        volume = instance.module_volume[module.type]
        efforts = {}
        if assembly_releases is None:
            efforts["weld"] = band["weld_person_min"]
        efforts["assembly"] = instance.assembly_at(module)["effort"]
        for operation, effort in efforts.items():
            segments = grouped[module.id, operation]
            if not segments:
                errors.append(f"{module.id} has no {operation} segments")
                continue
            require(len(segments) == len({row["day"] for row in segments}),
                    f"Multiple {operation} segments in one day for {module.id}")
            require(all(0 < row["crew"] <= band[f"{operation}_crew_limit"]
                        for row in segments), f"Crew limit for {module.id}/{operation}")
            reserved = sum(row["crew"] * (row["end_min"] - row["start_min"])
                           for row in segments)
            last_crew = max(segments, key=lambda row: row["end_min"])["crew"]
            valid = (reserved == effort if operation == "weld"
                     else effort <= reserved < effort + last_crew)
            require(valid,
                    f"Incorrect work effort for {module.id}/{operation}")
            start = min(row["start_min"] for row in segments)
            end = max(row["end_min"] for row in segments)
            boundaries[module.id, operation] = (start, end)
            if operation == "weld":
                kit_volume = 0
                for plate, quantity in instance.bom[module.type].items():
                    event("plate", plate, start, -quantity, module.id)
                    kit_volume += quantity * instance.plate_volume[plate]
                event("volume", "F", start, volume - kit_volume, module.id)
                event("F", module.type, end, 1, module.id)
            else:
                levels[module.slice, module.level].append((start, end))
                if assembly_releases is not None:
                    require(start >= assembly_releases[module.id],
                            f"Assembly precedes optimistic delivery for {module.id}")
                event("S", module.type, start, -1, module.id)
                event("volume", "S", end, -volume, module.id)

    finish = max((end for ((_, op), (_, end)) in boundaries.items()
                  if op == "assembly"), default=0)
    order = sorted(levels)
    for before, after in zip(order, order[1:]):
        if before[0] == after[0] or instance.policy == "sequential":
            require(max(end for _, end in levels[before])
                    <= min(start for start, _ in levels[after]),
                    f"Level precedence {before} → {after}")
    for operation, tariff in instance.labour.items():
        if assembly_releases is not None and operation != "assembly":
            continue
        core = staff[operation, 0]["core"]
        require(0 <= core <= tariff["core_limit"], f"{operation} core staffing limit")
        cost("core_hiring", operation, core * tariff["hire"])
        for day in range(instance.days):
            row = staff[operation, day]
            require(row["core"] == core, f"{operation} core staffing changes on day {day}")
            temp = row["temporary"]
            require(0 <= temp <= tariff["temp_limit"], f"{operation} temporary staffing limit")
            if day * DAY < finish:
                cost("core_pay", operation, core * tariff["regular"], day)
                cost("temporary_pay", operation, temp * tariff["temp"], day)
            else:
                require(temp == 0, f"{operation} temporary staff after completion")

    hired = {row["crane"]: row["contracted"] for row in tables["crane_contracts"]}
    require(sum(hired.values()) <= instance.crane_limit, "Crane contract limit")
    for crane, data in instance.cranes.items():
        require(not instance.fixed_cranes or hired[crane] == data["fixed"],
                f"Fixed crane contract for {crane}")
        cost("crane_contract", crane, hired[crane] * data["contract"])
    module_map = {module.id: module for module in instance.modules}
    placements = Counter()
    for row in tables["placements"]:
        crane, mid, day = row["crane"], row["module"], row["day"]
        module, data = module_map[mid], instance.cranes[crane]
        start, end = row["start_min"], row["end_min"]
        placements[mid] += 1
        require(hired[crane] and instance.module_volume[module.type] <= data["lift"],
                f"Ineligible crane {crane} for {mid}")
        require(end - start == instance.assembly_at(module)["placement"],
                f"Incorrect crane placement duration for {mid}")
        segments = grouped[mid, "assembly"]
        require(bool(segments) and start == min(s["start_min"] for s in segments)
                and any(s["start_min"] == start and s["end_min"] >= end for s in segments),
                f"Placement is outside first assembly segment for {mid}")
        equipment("crane", crane, day, start, end, data, data)
    for mid, module in module_map.items():
        require(placements[mid] == bool(instance.assembly_at(module)["placement"]),
                f"Incorrect placement count for {mid}")

    if assembly_releases is not None:
        for key, intervals in pools.items():
            for minute, usage in _sweep(intervals):
                require(0 <= usage <= capacity_checks[key], f"{key} at minute {minute}")
        require(finish == solver_finish <= instance.horizon,
                "Assembly completion differs from model or exceeds the horizon")
        return {"passed": not errors, "errors": errors, "completion_min": finish}

    cargo = defaultdict(list)
    for row in tables["cargo"]:
        cargo[row["trip"]].append(row)
    deliveries = []
    for row in tables["trips"]:
        trip, route = row["trip"], row["route"]
        origin, destination = ROUTES[route]
        data = instance.routes[route]
        start, arrival, end = row["start_min"], row["arrival_min"], row["return_end_min"]
        load_end = start + data["load_min"]
        unload_start = arrival - data["unload_min"]
        require(row["load_end_min"] == load_end
                and row["unload_start_min"] == unload_start
                and unload_start == load_end + data["travel_min"]
                and end == arrival + data["return_min"] and 0 <= start < arrival
                <= instance.horizon, f"Incorrect trip timing for {trip}")
        if origin == "F":
            offset = start // DAY * DAY
            require(offset + instance.cutting["open_min"] <= start
                    and load_end <= offset + instance.cutting["regular_end_min"],
                    f"Factory loading outside regular shift for {trip}")
        if destination == "S":
            offset = unload_start // DAY * DAY
            shift = instance.labour["assembly"]
            require(offset + shift["open_min"] <= unload_start
                    and arrival <= offset + shift["regular_end_min"],
                    f"Site unloading outside regular shift for {trip}")
            deliveries.append(arrival)
        volume = 0
        for load in cargo[trip]:
            quantity, kind = load["quantity"], load["type"]
            amount = quantity * instance.module_volume[kind]
            require(quantity > 0 and load["volume_vu"] == amount, f"Invalid cargo on {trip}")
            volume += amount
            event(origin, kind, start, -quantity, trip)
            event(destination, kind, arrival, quantity, trip)
        require(0 < volume <= instance.truck_capacity, f"Invalid trip volume for {trip}")
        event("volume", origin, start, -volume, trip)
        event("volume", destination, arrival, volume, trip)
        pool = "truck", route, None
        pools[pool].append((start, end, 1))
        capacity_checks[pool] = data["trucks"]
        cost("trip", route, data["price"], start // DAY)

    for (group, resource, day), intervals in pools.items():
        capacity = capacity_checks[group, resource, day]
        for minute, use in _sweep(intervals):
            require(0 <= use <= capacity, f"{group} {resource} capacity at minute {minute}")
            derived["resource_profile"].append(
                {"kind": group, "resource": resource, "day": day, "minute": minute,
                 "usage": use, "capacity": capacity})
        if group in {"line", "crane"}:
            tariff = (instance.lines if group == "line" else instance.cranes)[resource]
            cost(f"{group}_daily", resource, tariff["daily"], day)

    changes = defaultdict(Counter)
    for e in events:
        changes[e["balance"], e["key"]][e["minute"]] += e["change"]
    for location in instance.storage:
        for day in range(instance.days):
            changes["volume", location][(day + 1) * DAY] += 0
    for (balance, key), increments in changes.items():
        capacity = (instance.storage[key]["capacity"] if balance == "volume" else
                    instance.plate_demand[key] if balance == "plate" else
                    instance.type_demand[key])
        available = 0
        for minute, increment in sorted(increments.items()):
            available += increment
            require(0 <= available <= capacity,
                    f"{balance}/{key} balance {available} at minute {minute}")
            derived["inventory_profile"].append(
                {"balance": balance, "key": key, "minute": minute, "balance_after": available,
                 "capacity": capacity})
            if balance == "volume" and minute and minute % DAY == 0:
                day = minute // DAY - 1
                derived["midnight_stock"].append(
                    {"location": key, "day": day, "minute": minute, "volume_vu": available})
                cost("holding", key, available * instance.storage[key]["holding"], day)
        require(available == 0, f"Nonzero final inventory for {balance}/{key}")

    total = sum(row["cost_cu"] for row in costs)
    first = min(deliveries, default=None)
    require(finish == solver_finish, "Completion time differs from model")
    require(first == solver_delivery, "First delivery differs from model")
    require(total == solver_cost, f"Recomputed cost {total} differs from model {solver_cost}")
    tables.update(derived)
    return {
        "passed": not errors, "errors": errors, "completion_min": finish,
        "total_cost_cu": total, "first_site_delivery_min": first,
        "site_start_day": None if first is None else first // DAY,
    }
