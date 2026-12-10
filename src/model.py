"""Build the reviewed CP-SAT formulation C1–C12 and Obj.1–2."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ortools.sat.python import cp_model as cp

from .case_test import CaseTestPlan
from .cranes import add_cranes
from .cutting import add_cutting
from .instance import DAY, ROUTES, Instance, trip_start_windows
from .inventory import add_inventory
from .transport import add_transport
from .work_windows import assembly_groups, group_work_minutes, work_windows


@dataclass
class BuiltModel:
    """CP-SAT model and its variables needed to extract the chosen schedule."""

    model: cp.CpModel
    parts: dict
    cost: cp.LinearExpr
    finish: cp.IntVar


def _objective_floors(inst: Instance, finish_limit: int | None = None) -> tuple[int, int]:
    """Compute necessary capacity bounds for Obj.1–2 and C2, C4, C5, C7, C9."""
    data = inst.labour["assembly"]
    capacity = max(1, data["core_limit"] + data["temp_limit"])
    shift = data["end_min"] - data["open_min"]
    slice_minutes = defaultdict(int)
    for (slice_id, _), modules in assembly_groups(inst).items():
        slice_minutes[slice_id] += group_work_minutes(inst, modules)
    total_assembly = sum(inst.assembly_at(m)["effort"] for m in inst.modules)
    chain = (sum(slice_minutes.values()) if inst.policy == "sequential"
             else max(slice_minutes.values(), default=0))
    minutes = max(chain, (total_assembly + capacity - 1) // capacity)
    if minutes:
        day, minute = divmod(minutes - 1, shift)
        finish = day * DAY + data["open_min"] + minute + 1
    else:
        finish = 1

    cut = inst.cutting
    cutting_work = (sum(inst.plate_demand.values()) * cut["cut_min"]
                    + cut["initial_setup_min"]
                    + (len(inst.plate_demand) - 1)
                    * min(cut["initial_setup_min"], cut["changeover_min"]))
    cost = cutting_work * min(line["operating"] for line in inst.lines.values())
    cost += _equipment_day_floor(cutting_work, list(inst.lines.values()), [cut])
    site_volume = sum(inst.module_volume[m.type] for m in inst.modules)
    # Every outbound manifest is physically present immediately before loading.
    # Every site-bound manifest occupies site stock immediately upon arrival.
    caps = {loc: min(inst.truck_capacity, inst.storage[loc]["capacity"])
            or inst.truck_capacity for loc in ("F", "S")}
    outbound = (site_volume + caps["F"] - 1) // caps["F"]
    inbound = (site_volume + caps["S"] - 1) // caps["S"]
    prices = {route: data["price"] for route, data in inst.routes.items()}
    # The relaxed tariff is piecewise linear in the number of direct trips.
    # Its minimum is at zero or at one of the two trip-count breakpoints.
    cost += min(direct * prices["FS"] + max(0, outbound - direct) * prices["FW"]
                + max(0, inbound - direct) * prices["WS"]
                for direct in {0, outbound, inbound})
    weld_effort = sum(inst.bands[m.band]["weld_person_min"] for m in inst.modules)
    first_day_count = (finish - 1) // DAY + 1
    last_day_count = ((finish_limit or inst.horizon) - 1) // DAY + 1
    cost += min((
        _labour_cost_floor(inst.labour["weld"], weld_effort, days, days)
        + _labour_cost_floor(inst.labour["assembly"], total_assembly, days, days)
        for days in range(first_day_count, last_day_count + 1)
        if all(effort <= days * (data["end_min"] - data["open_min"])
               * (data["core_limit"] + data["temp_limit"])
               for data, effort in ((inst.labour["weld"], weld_effort),
                                    (inst.labour["assembly"], total_assembly)))
    ), default=0)
    available = [crane for crane in inst.cranes.values()
                 if not inst.fixed_cranes or crane["fixed"]]
    placement_total = sum(inst.assembly_at(m)["placement"] for m in inst.modules)
    if inst.fixed_cranes:
        cost += sum(crane["contract"] for crane in available)
    elif placement_total and available:
        cost += min(crane["contract"] for crane in available)
    if placement_total and available:
        cost += _equipment_day_floor(placement_total, available, available)
    for module in inst.modules:
        rates = (crane["operating"] for crane in available
                 if crane["lift"] >= inst.module_volume[module.type])
        cost += inst.assembly_at(module)["placement"] * min(rates, default=0)
    return cost, finish


def _equipment_day_floor(
    workload: int, tariffs: list[dict[str, int]], windows: list[dict[str, int]],
) -> int:
    """Bound activation and overtime cost in C12 from unavoidable equipment work."""
    full = max(w["end_min"] - w["open_min"] for w in windows)
    regular = max(w["regular_end_min"] - w["open_min"] for w in windows)
    daily = min(row["daily"] for row in tariffs)
    overtime = min(row["overtime"] for row in tariffs)
    first = (workload + full - 1) // full
    regular_days = (workload + regular - 1) // regular
    return min(uses * daily + max(0, workload - uses * regular) * overtime
               for uses in {first, max(first, regular_days - 1), regular_days})


def _labour_cost_floor(
    tariff: dict[str, int], effort: int, first_days: int, last_days: int,
) -> int:
    """Relax C1--C3 and Obj.1 to total worker-days and overtime person-minutes.

    Each core worker is paid for all project days. With fixed core headcount
    and project length, the temporary-day tariff is piecewise linear up to
    the number of regular worker-days that would cover the full workload.

    Parameters
    ----------
    tariff : dict of str to int
        Shift, workforce limits and integer cost rates for one labour pool.
    effort : int
        Required person-minutes.
    first_days, last_days : int
        Inclusive bounds on the paid project length, in days.

    Returns
    -------
    int
        A lower bound in currency quanta.
    """
    regular = tariff["regular_end_min"] - tariff["open_min"]
    full = tariff["end_min"] - tariff["open_min"]
    full_days = (effort + full - 1) // full
    regular_days = (effort + regular - 1) // regular if regular else 0
    best = None
    for days in range(first_days, last_days + 1):
        for core in range(tariff["core_limit"] + 1):
            paid_core = days * core
            minimum = max(0, full_days - paid_core)
            maximum = days * tariff["temp_limit"]
            if minimum > maximum:
                continue
            kink = regular_days - paid_core
            for temporary in {minimum, min(maximum, max(minimum, kink - 1)),
                              min(maximum, max(minimum, kink))}:
                overtime = max(0, effort - regular * (paid_core + temporary))
                cost = (core * tariff["hire"] + paid_core * tariff["regular"]
                        + temporary * tariff["temp"] + overtime * tariff["overtime"])
                best = cost if best is None else min(best, cost)
    return best if best is not None else 0


def hint_case_test(built: BuiltModel, instance: Instance, schedule: dict) -> None:
    """Hint the work, staffing, crane and trip decisions for the case test."""
    model, parts = built.model, built.parts
    last_day = max(key[2] for key in schedule["work"])
    for key, row in parts["work"].items():
        start, end, crew = schedule["work"][key]
        for var, value in (("start", start), ("end", end), ("crew", crew)):
            model.add_hint(row[var], value)
    for (operation, day), (core, temp, _) in parts["staff"].items():
        tariff = instance.labour[operation]
        if day == 0:
            model.add_hint(core, tariff["core_limit"])
        model.add_hint(temp, tariff["temp_limit"] if day <= last_day else 0)
    for crane, var in parts["contracted"].items():
        model.add_hint(var, int(crane in schedule["cranes"]))
    for key, (var, _, _) in parts["placements"].items():
        model.add_hint(var, schedule["placements"].get(key, 0))
    for key, row in parts["trips"].items():
        trip = schedule["trips"].get(key)
        model.add_hint(row["active"], int(trip is not None))
        times = trip or (instance.horizon,) * 3
        for field, time in zip(("start", "arrival", "end"), times):
            model.add_hint(row[field], time)


def _work(
    model: cp.CpModel, inst: Instance, parts: dict, finish: cp.IntVar,
    test: CaseTestPlan | None, windows: dict[tuple[str, str], tuple[int, int]],
    *, assembly_only: bool = False,
) -> list:
    """Schedule daily work and labour budgets (C1–C3)."""
    cost = []
    work, endpoints, staff = {}, {}, {}
    pools = defaultdict(list)
    paid = []
    for day in range(inst.days):
        used = model.new_bool_var(f"paid_{day}")
        model.add(finish > day * DAY).only_enforce_if(used)
        model.add(finish <= day * DAY).only_enforce_if(~used)
        paid.append(used)

    for op, data in inst.labour.items():
        if assembly_only and op != "assembly":
            continue
        core = model.new_int_var(0, data["core_limit"], f"{op}_core")
        cost.append(core * data["hire"])
        for day in range(inst.days):
            temp = model.new_int_var(0, data["temp_limit"], f"{op}_{day}_temp")
            model.add(temp == 0).only_enforce_if(~paid[day])
            paid_core = model.new_int_var(0, data["core_limit"], f"{op}_{day}_paid")
            model.add(paid_core == core).only_enforce_if(paid[day])
            model.add(paid_core == 0).only_enforce_if(~paid[day])
            pool = model.new_int_var(0, data["core_limit"] + data["temp_limit"],
                                     f"{op}_{day}_pool")
            model.add(pool == core + temp)
            staff[op, day] = (core, temp, pool)
            cost.append(data["regular"] * paid_core + data["temp"] * temp)

        for module in inst.modules:
            band = inst.bands[module.band]
            effort = (band["weld_person_min"] if op == "weld"
                      else inst.assembly_at(module)["effort"])
            crew_max = min(band[f"{op}_crew_limit"], effort)
            reserved_max = effort + (crew_max - 1 if op == "assembly" else 0)
            crews = []
            starts, ends, efforts = [], [], []
            release, deadline = windows.get((module.id, op), (0, inst.horizon))
            candidate_days = range(inst.days) if test is None else [test.module_day[module.id]]
            for day in candidate_days:
                name = f"{module.id}_{op}_{day}"
                offset = day * DAY
                lower = max(offset + data["open_min"], release)
                upper = min(offset + data["end_min"], deadline)
                if lower >= upper:
                    continue
                day_max = min(upper - lower, effort)
                active = model.new_bool_var(f"{name}_use")
                start = model.new_int_var_from_domain(cp.Domain.from_intervals([
                    (lower, upper - 1),
                    (inst.horizon, inst.horizon),
                ]), f"{name}_start")
                end = model.new_int_var_from_domain(cp.Domain.from_intervals([
                    (0, 0), (lower + 1, upper),
                ]), f"{name}_end")
                duration = model.new_int_var(0, day_max, f"{name}_duration")
                crew = model.new_int_var(0, crew_max, f"{name}_crew")
                effort_day = model.new_int_var(0, reserved_max, f"{name}_effort")
                model.add(duration >= active)
                model.add(duration <= day_max * active)
                model.add(crew >= active)
                model.add(crew <= crew_max * active)
                model.add(start == inst.horizon).only_enforce_if(~active)
                model.add(end == 0).only_enforce_if(~active)
                interval = model.new_optional_interval_var(
                    start, duration, end, active, name,
                )
                model.add_multiplication_equality(effort_day, [crew, duration])
                pools[op, day].append((interval, crew, effort_day))
                work[module.id, op, day] = {
                    "active": active, "start": start, "end": end, "crew": crew,
                    "effort": effort_day, "duration": duration,
                }
                if not assembly_only:
                    late = model.new_int_var(0, DAY, f"{name}_late_end")
                    model.add_max_equality(late, [0, end - offset - data["regular_end_min"]])
                    ot = model.new_int_var(0, day_max, f"{name}_overtime_minutes")
                    model.add_min_equality(ot, [duration, late])
                    premium = model.new_int_var(0, reserved_max, f"{name}_ot_effort")
                    model.add_multiplication_equality(premium, [crew, ot])
                    work[module.id, op, day]["overtime"] = premium
                    cost.append(premium * data["overtime"])
                if test is not None:
                    model.add(active == 1)
                    if op == "weld":
                        model.add(start >= max(minute for _, minute
                                               in test.kit_plates[module.id]))
                crews.append(crew)
                starts.append(start)
                ends.append(end)
                efforts.append(effort_day)
            reserved = sum(efforts)
            if op == "weld":
                model.add(reserved == effort)
            else:
                model.add(reserved >= effort)
            first = model.new_int_var(0, inst.horizon, f"{module.id}_{op}_first")
            last = model.new_int_var(0, inst.horizon, f"{module.id}_{op}_last")
            model.add_min_equality(first, starts or [inst.horizon])
            model.add_max_equality(last, ends or [0])
            if op == "assembly" and ends:
                final_crew = model.new_int_var(1, crew_max, f"{module.id}_final_crew")
                final_segments = []
                for end, crew in zip(ends, crews):
                    final = model.new_bool_var(f"{end.name}_final")
                    model.add(end == last).only_enforce_if(final)
                    model.add(final_crew == crew).only_enforce_if(final)
                    final_segments.append(final)
                model.add_exactly_one(final_segments)
                model.add(reserved < effort + final_crew)
            endpoints[module.id, op] = (first, last)

    for key, entries in pools.items():
        op, _ = key
        shift = inst.labour[op]["end_min"] - inst.labour[op]["open_min"]
        pool = staff[key][2]
        model.add_cumulative([x[0] for x in entries], [x[1] for x in entries],
                             pool)
        model.add(sum(x[2] for x in entries) <= shift * pool)
    parts.update(work=work, endpoints=endpoints, staff=staff, paid=paid)
    return cost


def _assembly_order(
    model: cp.CpModel, inst: Instance, parts: dict, finish: cp.IntVar,
) -> None:
    """Apply slice-level precedence and actual makespan (C9, Obj.2)."""
    groups = defaultdict(list)
    ends = []
    for module in inst.modules:
        start, end = parts["endpoints"][module.id, "assembly"]
        groups[module.slice, module.level].append((start, end))
        ends.append(end)
    order = sorted(groups)
    for earlier, later in zip(order, order[1:]):
        if earlier[0] == later[0] or inst.policy == "sequential":
            boundary = model.new_int_var(0, inst.horizon, f"level_finish_{earlier}")
            model.add_max_equality(boundary, [end for _, end in groups[earlier]])
            for start, _ in groups[later]:
                model.add(start >= boundary)
    model.add_max_equality(finish, ends)


def _test_cuts(model: cp.CpModel, inst: Instance, parts: dict, test: CaseTestPlan) -> list:
    """Use fixed cut sequences and reconcile their C5–C6 and C12 quantities."""
    cuts, cost = {}, []
    by_line = defaultdict(list)
    for row in test.cuts:
        line, day, slot = row["line"], row["day"], row["slot"]
        start, end = row["start"], row["end"]
        cuts[line, day, slot] = {
            "active": True, "plates": {row["plate"]: True},
            "start": model.new_constant(start), "end": model.new_constant(end),
        }
        by_line[line, day].append((start, end))
    for (line, day), intervals in by_line.items():
        tariff = inst.lines[line]
        close = day * DAY + inst.cutting["regular_end_min"]
        cost.append(tariff["daily"] + sum(
            (end - start) * tariff["operating"]
            + max(0, end - max(start, close)) * tariff["overtime"]
            for start, end in intervals
        ))
    parts["cuts"] = cuts
    return cost


def _test_transport(
    model: cp.CpModel, inst: Instance, parts: dict, test: CaseTestPlan,
) -> list:
    """Choose trip paths and times for the fixed bundles under C7–C10."""
    types = {module.id: module.type for module in inst.modules}
    route_windows = {route: trip_start_windows(inst, route) for route in ROUTES}
    trips, cost, deliveries = {}, [], []
    fleet = defaultdict(list)
    occupancy = defaultdict(list)

    def occupy(
        location: str, day: int, start, end, volume: int, name: str, active=None,
    ) -> None:
        duration = model.new_int_var(0, DAY, f"{name}_storage_duration")
        if active is None:
            interval = model.new_interval_var(start, duration, end, name)
        else:
            interval = model.new_optional_interval_var(start, duration, end, active, name)
        occupancy[location, day].append((interval, volume))

    for index, bundle in enumerate(test.bundles):
        day = bundle["day"]
        counts = defaultdict(int)
        for module in bundle["modules"]:
            counts[types[module]] += 1
        via = model.new_bool_var(f"via_warehouse_{index}")
        local = {}
        for route, data in inst.routes.items():
            active = model.new_bool_var(f"{route}_{index}_use")
            model.add(active == (1 - via if route == "FS" else via))
            if not data["trucks"]:
                model.add(active == 0)
                continue
            forward = data["load_min"] + data["travel_min"] + data["unload_min"]
            lower = day * DAY
            upper = (day + 1) * DAY - 1 - forward
            windows = [(max(a, lower), min(b, upper)) for a, b in route_windows[route]
                       if max(a, lower) <= min(b, upper)]
            if not windows:
                model.add(active == 0)
                continue
            name = f"{route}_{index}"
            start = model.new_int_var_from_domain(
                cp.Domain.from_intervals([*windows, (inst.horizon, inst.horizon)]),
                f"{name}_start")
            model.add(start == inst.horizon).only_enforce_if(~active)
            model.add(start < inst.horizon).only_enforce_if(active)
            arrival = model.new_int_var(0, inst.horizon, f"{name}_arrival")
            model.add(arrival == start + forward * active)
            end = model.new_int_var(0, inst.horizon + data["return_min"], f"{name}_end")
            model.add(end == arrival + data["return_min"] * active)
            fleet[route].append(model.new_optional_interval_var(
                start, forward + data["return_min"], end, active, name))
            trips[route, index] = {
                "active": active, "start": start, "arrival": arrival, "end": end,
                "counts": {kind: amount * active for kind, amount in counts.items()},
            }
            local[route] = (active, start, arrival)
            cost.append(data["price"] * active)
            if route in {"FW", "FS"}:
                for module in bundle["modules"]:
                    model.add(start >= parts["endpoints"][module, "weld"][1]
                              ).only_enforce_if(active)
            if route in {"FS", "WS"}:
                deliveries.append(arrival)
                for module in bundle["modules"]:
                    model.add(parts["endpoints"][module, "assembly"][0] >= arrival
                              ).only_enforce_if(active)
        if "FW" in local and "WS" in local:
            occupy("W", day, local["FW"][2], local["WS"][1], bundle["volume"],
                   f"warehouse_{index}", via)
        load_start = model.new_int_var(day * DAY, (day + 1) * DAY - 1,
                                       f"bundle_{index}_leaves_factory")
        received = model.new_int_var(day * DAY, (day + 1) * DAY - 1,
                                     f"bundle_{index}_arrives_site")
        for route, (active, start, arrival) in local.items():
            if route in {"FW", "FS"}:
                model.add(load_start == start).only_enforce_if(active)
            if route in {"WS", "FS"}:
                model.add(received == arrival).only_enforce_if(active)
        for module in bundle["modules"]:
            weld_start = parts["endpoints"][module, "weld"][0]
            assembly_end = parts["endpoints"][module, "assembly"][1]
            volume = inst.module_volume[types[module]]
            occupy("F", day, weld_start, load_start, volume, f"factory_{module}")
            occupy("S", day, received, assembly_end, volume, f"site_{module}")
            for number, (plate, cut_end) in enumerate(test.kit_plates[module]):
                occupy("F", day, cut_end, weld_start, inst.plate_volume[plate],
                       f"plate_{module}_{number}")
    for route, intervals in fleet.items():
        model.add_cumulative(intervals, [1] * len(intervals), inst.routes[route]["trucks"])
    for (location, _), intervals in occupancy.items():
        model.add_cumulative([x[0] for x in intervals], [x[1] for x in intervals],
                             inst.storage[location]["capacity"])
    first = model.new_int_var(0, inst.horizon, "first_site_delivery")
    model.add_min_equality(first, deliveries or [inst.horizon])
    parts.update(trips=trips, first_delivery=first)
    return cost


def build_model(
    instance: Instance, objective: str, case_test: CaseTestPlan | None = None,
    *, finish_limit: int | None = None,
    endpoint_bands: dict[tuple[str, str], tuple[int, int, int, int]] | None = None,
) -> BuiltModel:
    """Build C1–C12, minimizing either Obj.1 (cost) or Obj.2 (completion time)."""
    if objective not in {"cost", "makespan"}:
        raise ValueError(f"Unknown objective {objective!r}")
    if finish_limit is not None and not 1 <= finish_limit <= instance.horizon:
        raise ValueError("Completion deadline must fall within the planning horizon")
    model = cp.CpModel()
    parts = {}
    windows, earliest_finish = (
        work_windows(instance, finish_limit, placement_ramp=True)
        if case_test is None else ({}, 0)
    )
    for key, (start_lo, _, _, end_hi) in (endpoint_bands or {}).items():
        lo, hi = windows[key]
        windows[key] = max(lo, start_lo), min(hi, end_hi)
    finish = model.new_int_var(1, finish_limit or instance.horizon, "makespan")
    costs = _work(model, instance, parts, finish, case_test, windows)
    for key, (start_lo, start_hi, end_lo, end_hi) in (endpoint_bands or {}).items():
        first, last = parts["endpoints"][key]
        model.add_linear_constraint(first, start_lo, start_hi)
        model.add_linear_constraint(last, end_lo, end_hi)
    if case_test is None:
        costs.extend(add_cutting(model, instance, parts))
        costs.extend(add_transport(model, instance, parts))
    else:
        costs.extend(_test_cuts(model, instance, parts, case_test))
        costs.extend(_test_transport(model, instance, parts, case_test))
    costs.extend(add_cranes(model, instance, parts))
    _assembly_order(model, instance, parts, finish)
    if case_test is None:
        volume_nights = add_inventory(model, instance, parts)
        costs.extend(value * instance.storage[location]["holding"]
                     for location, value in volume_nights.items())
    # In the case test, matching cut kits and fixed bundle quantities enforce
    # C10 with precedence, with cumulative occupied-volume intervals. Each
    # day's production reaches assembly that same day, so C11 is exactly zero.
    cost = cp.LinearExpr.sum(costs)
    cost_floor, time_floor = _objective_floors(instance, finish_limit)
    time_floor = max(time_floor, earliest_finish)
    model.add(cost >= cost_floor)
    model.add(finish >= time_floor)
    parts["objective_floors"] = {"cost_cu": cost_floor, "completion_min": time_floor}
    model.minimize(cost if objective == "cost" else finish)
    return BuiltModel(model, parts, cost, finish)


def build_assembly_relaxation(instance: Instance, finish_limit: int | None = None) -> BuiltModel:
    """Keep C1–C4 and C9 for assembly, with optimistic release windows from C5–C8."""
    windows, release_floor = work_windows(instance, finish_limit, placement_ramp=True)
    floor = max(release_floor, _objective_floors(instance)[1])
    model = cp.CpModel()
    finish = model.new_int_var(1, instance.horizon, "makespan")
    parts = {"assembly_releases": {m.id: windows[m.id, "assembly"][0]
                                  for m in instance.modules},
             "objective_floors": {"completion_min": floor}}
    _work(model, instance, parts, finish, None, windows, assembly_only=True)
    add_cranes(model, instance, parts, charge_costs=False)
    _assembly_order(model, instance, parts, finish)
    for key, modules in assembly_groups(instance).items():
        endpoints = [parts["endpoints"][m.id, "assembly"] for m in modules]
        first = model.new_int_var(0, instance.horizon, f"group_{key}_start")
        last = model.new_int_var(0, instance.horizon, f"group_{key}_finish")
        model.add_min_equality(first, [start for start, _ in endpoints])
        model.add_max_equality(last, [end for _, end in endpoints])
        model.add(last - first >= group_work_minutes(instance, modules, placement_ramp=True))
    model.add(finish >= floor)
    if finish_limit is not None:
        model.add(finish <= finish_limit)
    model.minimize(finish)
    return BuiltModel(model, parts, cp.LinearExpr.sum([]), finish)
