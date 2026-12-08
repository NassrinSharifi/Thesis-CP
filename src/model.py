"""Build the reviewed CP-SAT formulation C1–C12 and Obj.1–2."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ortools.sat.python import cp_model as cp

from .case_test import CaseTestPlan
from .instance import DAY, ROUTES, Instance, trip_start_windows
from .inventory import add_inventory


@dataclass
class BuiltModel:
    """CP-SAT model and its variables needed to extract the chosen schedule."""

    model: cp.CpModel
    parts: dict
    cost: cp.LinearExpr
    finish: cp.IntVar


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


def _overtime(
    model: cp.CpModel, start: cp.IntVar, end: cp.IntVar | cp.LinearExpr,
    close: int, present: cp.IntVar, name: str,
) -> cp.IntVar:
    """Count active minutes past regular closing (C3a, C12b–c)."""
    late_start = model.new_int_var(0, DAY, f"{name}_late_start")
    late_end = model.new_int_var(0, DAY, f"{name}_late_end")
    # Inactive intervals may use sentinel endpoints outside this shift.
    bounded_start = model.new_int_var(0, close + DAY, f"{name}_start_for_ot")
    bounded_end = model.new_int_var(0, close + DAY, f"{name}_end_for_ot")
    model.add(bounded_start == start).only_enforce_if(present)
    model.add(bounded_end == end).only_enforce_if(present)
    model.add(bounded_start == 0).only_enforce_if(~present)
    model.add(bounded_end == 0).only_enforce_if(~present)
    model.add_max_equality(late_start, [0, bounded_start - close])
    model.add_max_equality(late_end, [0, bounded_end - close])
    minutes = model.new_int_var(0, DAY, f"{name}_ot")
    model.add(minutes == late_end - late_start)
    return minutes


def _equipment_cost(
    model: cp.CpModel, minutes: list, overtime: list, data: dict, name: str,
) -> cp.LinearExpr:
    """Charge occupied and overtime minutes and any daily fee (C12, Obj.1)."""
    active = model.new_bool_var(f"{name}_active")
    model.add(sum(minutes) >= 1).only_enforce_if(active)
    model.add(sum(minutes) == 0).only_enforce_if(~active)
    return (data["daily"] * active + data["operating"] * sum(minutes)
            + data["overtime"] * sum(overtime))


def _work(
    model: cp.CpModel, inst: Instance, parts: dict, finish: cp.IntVar,
    test: CaseTestPlan | None,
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
            day_max = min(data["end_min"] - data["open_min"], effort)
            starts, ends, efforts = [], [], []
            candidate_days = range(inst.days) if test is None else [test.module_day[module.id]]
            for day in candidate_days:
                name = f"{module.id}_{op}_{day}"
                offset = day * DAY
                active = model.new_bool_var(f"{name}_use")
                start = model.new_int_var_from_domain(cp.Domain.from_intervals([
                    (offset + data["open_min"], offset + data["end_min"]),
                    (inst.horizon, inst.horizon),
                ]), f"{name}_start")
                end = model.new_int_var_from_domain(cp.Domain.from_intervals([
                    (0, 0), (offset + data["open_min"], offset + data["end_min"]),
                ]), f"{name}_end")
                duration = model.new_int_var(0, day_max, f"{name}_duration")
                crew = model.new_int_var(0, crew_max, f"{name}_crew")
                effort_day = model.new_int_var(0, effort, f"{name}_effort")
                model.add(duration >= active)
                model.add(duration <= day_max * active)
                model.add(crew >= active)
                model.add(crew <= crew_max * active)
                model.add(start == inst.horizon).only_enforce_if(~active)
                model.add(end == 0).only_enforce_if(~active)
                model.add(start >= offset + data["open_min"]).only_enforce_if(active)
                model.add(end <= offset + data["end_min"]).only_enforce_if(active)
                interval = model.new_optional_interval_var(
                    start, duration, end, active, name,
                )
                model.add_multiplication_equality(effort_day, [crew, duration])
                ot = _overtime(model, start, end, offset + data["regular_end_min"],
                               active, name)
                overtime_effort = model.new_int_var(0, effort, f"{name}_ot_effort")
                model.add_multiplication_equality(overtime_effort, [crew, ot])
                cost.append(overtime_effort * data["overtime"])
                pools[op, day].append((interval, crew))
                work[module.id, op, day] = {
                    "active": active, "start": start, "end": end, "crew": crew,
                    "effort": effort_day, "overtime": overtime_effort,
                    "duration": duration,
                }
                if test is not None:
                    model.add(active == 1)
                    if op == "weld":
                        model.add(start >= max(minute for _, minute
                                               in test.kit_plates[module.id]))
                starts.append(start)
                ends.append(end)
                efforts.append(effort_day)
            model.add(sum(efforts) == effort)
            first = model.new_int_var(0, inst.horizon, f"{module.id}_{op}_first")
            last = model.new_int_var(0, inst.horizon, f"{module.id}_{op}_last")
            model.add_min_equality(first, starts)
            model.add_max_equality(last, ends)
            endpoints[module.id, op] = (first, last)

    for key, entries in pools.items():
        model.add_cumulative([x[0] for x in entries], [x[1] for x in entries],
                             staff[key][2])
    parts.update(work=work, endpoints=endpoints, staff=staff, paid=paid)
    return cost


def _cutting(model: cp.CpModel, inst: Instance, parts: dict) -> list:
    """Add ordered slots, setup carryover, and cutting cost (C5–C6, C12)."""
    data = inst.cutting
    plates = {plate: index for index, plate in enumerate(inst.plate_demand, 1)}
    demand = defaultdict(list)
    slots = min(sum(inst.plate_demand.values()),
                (data["end_min"] - data["open_min"]) // data["cut_min"])
    cuts, cost = {}, []
    durations = [0, data["cut_min"], data["cut_min"] + data["initial_setup_min"],
                 data["cut_min"] + data["changeover_min"]]
    initial = [(0, 0, 0), *((p, p, durations[2]) for p in plates.values())]
    for line, tariff in inst.lines.items():
        setting = 0
        for day in range(inst.days):
            previous = None
            minutes, overtime = [], []
            opening = day * DAY + data["open_min"]
            closing = day * DAY + data["end_min"]
            for slot in range(slots):
                name = f"{line}_{day}_cut{slot}"
                used = model.new_bool_var(f"{name}_use")
                flags = {plate: model.new_bool_var(f"{name}_{plate}")
                         for plate in plates}
                model.add(sum(flags.values()) == used)
                for plate, flag in flags.items():
                    demand[plate].append(flag)
                selected = model.new_int_var(0, len(plates), f"{name}_selected")
                model.add(selected == sum(plates[p] * flag for p, flag in flags.items()))
                after = model.new_int_var(0, len(plates), f"{name}_setting")
                duration = model.new_int_var_from_domain(
                    cp.Domain.from_values(durations), f"{name}_duration")
                if isinstance(setting, int):
                    model.add_allowed_assignments([selected, after, duration], initial)
                else:
                    same = model.new_bool_var(f"{name}_same")
                    unprepared = model.new_bool_var(f"{name}_unprepared")
                    model.add(setting == selected).only_enforce_if(same)
                    model.add(setting != selected).only_enforce_if(~same)
                    model.add(setting == 0).only_enforce_if(unprepared)
                    model.add(setting != 0).only_enforce_if(~unprepared)
                    model.add(after == selected).only_enforce_if(used)
                    model.add(after == setting).only_enforce_if(~used)
                    model.add(duration == 0).only_enforce_if(~used)
                    model.add(duration == durations[1]).only_enforce_if([used, same])
                    model.add(duration == durations[2]).only_enforce_if([used, unprepared])
                    model.add(duration == durations[3]).only_enforce_if(
                        [used, ~same, ~unprepared])
                setting = after
                start = model.new_int_var(opening, closing, f"{name}_start")
                end = model.new_int_var(opening, closing, f"{name}_end")
                model.add(end == start + duration)
                model.add(start == opening).only_enforce_if(~used)
                if previous is not None:
                    model.add_implication(used, previous["active"])
                    model.add(start >= previous["end"]).only_enforce_if(used)
                ot = _overtime(model, start, end, day * DAY + data["regular_end_min"],
                               used, name)
                cut = {"active": used, "plates": flags, "start": start,
                       "end": end, "duration": duration}
                cuts[line, day, slot] = previous = cut
                minutes.append(duration)
                overtime.append(ot)
            cost.append(_equipment_cost(model, minutes, overtime, tariff,
                                        f"{line}_{day}_cutting"))
    for plate, count in inst.plate_demand.items():
        model.add(sum(demand[plate]) == count)
    parts["cuts"] = cuts
    return cost


def _cranes(model: cp.CpModel, inst: Instance, parts: dict) -> list:
    """Choose cranes and reserve only the first placement (C4, C12)."""
    contracted, placements, required = {}, {}, defaultdict(list)
    cost = []
    for crane, data in inst.cranes.items():
        hired = model.new_bool_var(f"{crane}_hired")
        contracted[crane] = hired
        if inst.fixed_cranes:
            model.add(hired == data["fixed"])
        cost.append(hired * data["contract"])
        for day in range(inst.days):
            intervals, minutes, overtime = [], [], []
            for module in inst.modules:
                delta = inst.assembly_at(module)["placement"]
                segment = parts["work"].get((module.id, "assembly", day))
                if (segment is None or not delta
                        or inst.module_volume[module.type] > data["lift"]
                        or delta > data["end_min"] - data["open_min"]):
                    continue
                name = f"{crane}_{day}_{module.id}"
                flag = model.new_bool_var(f"{name}_place")
                start = segment["start"]
                end = start + delta
                model.add_implication(flag, hired)
                model.add_implication(flag, segment["active"])
                model.add(start == parts["endpoints"][module.id, "assembly"][0]
                          ).only_enforce_if(flag)
                model.add(segment["duration"] >= delta).only_enforce_if(flag)
                model.add(start >= day * DAY + data["open_min"]).only_enforce_if(flag)
                model.add(end <= day * DAY + data["end_min"]).only_enforce_if(flag)
                intervals.append(model.new_optional_fixed_size_interval_var(
                    start, delta, flag, name))
                minutes.append(delta * flag)
                overtime.append(_overtime(
                    model, start, end, day * DAY + data["regular_end_min"], flag, name))
                required[module.id].append(flag)
                placements[crane, day, module.id] = (flag, start, delta)
            model.add_no_overlap(intervals)
            cost.append(_equipment_cost(model, minutes, overtime, data, f"{crane}_{day}"))
    model.add(sum(contracted.values()) <= inst.crane_limit)
    for module in inst.modules:
        if inst.assembly_at(module)["placement"]:
            model.add(sum(required[module.id]) == 1)
    parts.update(placements=placements, contracted=contracted)
    return cost


def _transport(model: cp.CpModel, inst: Instance, parts: dict) -> list:
    """Build consolidated trips, dedicated truck pools, and first delivery (C7–C8)."""
    trips, cost, deliveries = {}, [], []
    for route, data in inst.routes.items():
        windows = trip_start_windows(inst, route)
        if not windows or not data["trucks"]:
            continue
        forward = data["load_min"] + data["travel_min"] + data["unload_min"]
        round_trip = forward + data["return_min"]
        bounds = {m: min(demand, inst.truck_capacity // inst.module_volume[m])
                  for m, demand in inst.type_demand.items()
                  if inst.module_volume[m] <= inst.truck_capacity}
        intervals, starts = [], []
        for index in range(len(inst.modules)):
            name = f"{route}_{index}"
            active = model.new_bool_var(f"{name}_use")
            start = model.new_int_var_from_domain(
                cp.Domain.from_intervals([*windows, (inst.horizon, inst.horizon)]),
                f"{name}_start")
            model.add(start == inst.horizon).only_enforce_if(~active)
            model.add(start < inst.horizon).only_enforce_if(active)
            if starts:
                model.add(starts[-1] <= start)
            starts.append(start)
            arrival = model.new_int_var(0, inst.horizon, f"{name}_arrival")
            model.add(arrival == start + forward * active)
            end = model.new_int_var(0, inst.horizon + data["return_min"], f"{name}_end")
            model.add(end == arrival + data["return_min"] * active)
            intervals.append(model.new_optional_interval_var(
                start, round_trip, end, active, name))
            bits, counts = {}, {}
            for m, bound in bounds.items():
                flags = [model.new_bool_var(f"{name}_{m}_{b}")
                         for b in range(bound.bit_length())]
                quantity = model.new_int_var(0, bound, f"{name}_{m}_count")
                model.add(quantity == sum(2**b * flag for b, flag in enumerate(flags)))
                bits[m], counts[m] = flags, quantity
            model.add(sum(counts.values()) >= active)
            model.add(sum(inst.module_volume[m] * q for m, q in counts.items())
                      <= inst.truck_capacity * active)
            if ROUTES[route][1] == "S":
                deliveries.append(arrival)
            trips[route, index] = {
                "active": active, "start": start, "arrival": arrival, "end": end,
                "bits": bits, "counts": counts,
            }
            cost.append(data["price"] * active)
        model.add_cumulative(intervals, [1] * len(intervals), data["trucks"])
    first = model.new_int_var(0, inst.horizon, "first_site_delivery")
    model.add_min_equality(first, deliveries or [inst.horizon])
    parts.update(trips=trips, first_delivery=first)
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
) -> BuiltModel:
    """Build C1–C12, minimizing either Obj.1 (cost) or Obj.2 (completion time)."""
    if objective not in {"cost", "makespan"}:
        raise ValueError(f"Unknown objective {objective!r}")
    model = cp.CpModel()
    parts = {}
    finish = model.new_int_var(1, instance.horizon, "makespan")
    costs = _work(model, instance, parts, finish, case_test)
    if case_test is None:
        costs.extend(_cutting(model, instance, parts))
        costs.extend(_transport(model, instance, parts))
    else:
        costs.extend(_test_cuts(model, instance, parts, case_test))
        costs.extend(_test_transport(model, instance, parts, case_test))
    costs.extend(_cranes(model, instance, parts))
    _assembly_order(model, instance, parts, finish)
    if case_test is None:
        parts["midnight"] = add_inventory(model, instance, parts)
        costs.extend(value * instance.storage[location]["holding"]
                     for (location, _), value in parts["midnight"].items())
    # In the case test, matching cut kits and fixed bundle quantities enforce
    # C10 with precedence, with cumulative occupied-volume intervals. Each
    # day's production reaches assembly that same day, so C11 is exactly zero.
    cost = cp.LinearExpr.sum(costs)
    model.minimize(cost if objective == "cost" else finish)
    return BuiltModel(model, parts, cost, finish)
