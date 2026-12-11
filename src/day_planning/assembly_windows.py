"""Retime assembly in one-day CP-SAT windows around an executable plan.

Fabrication, truck manifests and their schedules are fixed. The selected
assembly days, crew sizes, segment lengths and crane assignments are also
fixed. The solver chooses minute starts under releases, simultaneous resource
use, and site capacity. This is an incumbent search, with a restricted scope.
"""

from collections import defaultdict
from copy import deepcopy
from time import perf_counter

from ortools.sat.python import cp_model as cp

from src.instance import DAY, Instance
from src.schedule import Tables, verify
from src.warm_start import match_shipments
from src.work_windows import assembly_groups


def _overtime(model: cp.CpModel, start, duration: int, close: int, latest: int):
    """Return the occupied interval's minutes after the regular shift."""
    late_start = model.new_int_var(0, max(0, latest - close), "late_start")
    late_end = model.new_int_var(0, max(0, latest - close), "late_end")
    model.add_max_equality(late_start, [0, start - close])
    model.add_max_equality(late_end, [0, start + duration - close])
    return late_end - late_start


def _overtime_charge(inst: Instance, tables: Tables) -> int:
    """Price actual assembly labour and crane overtime on a timetable."""
    result = 0
    for row in tables["work"]:
        if row["operation"] == "assembly":
            labour = inst.labour["assembly"]
            close = DAY * row["day"] + labour["regular_end_min"]
            result += labour["overtime"] * row["crew"] * max(
                0, row["end_min"] - max(row["start_min"], close),
            )
    for row in tables["placements"]:
        crane = inst.cranes[row["crane"]]
        close = DAY * row["day"] + crane["regular_end_min"]
        result += crane["overtime"] * max(0, row["end_min"] - max(row["start_min"], close))
    return result


def retime_assembly_windows(
    inst: Instance,
    seed: Tables,
    expected: tuple[int, int, int],
    *, seconds_per_window: float,
    workers: int,
    random_seed: int,
) -> tuple[Tables, dict]:
    """Build one day at a time, carrying site inventory and assembly progress."""
    tables = deepcopy(seed)
    checked = verify(inst, tables, *expected)
    if not checked["passed"]:
        raise ValueError(checked["errors"])

    started, ended = {}, {}
    daily = defaultdict(list)
    for row in tables["work"]:
        key = row["module"], row["operation"]
        started[key] = min(started.get(key, row["start_min"]), row["start_min"])
        ended[key] = max(ended.get(key, 0), row["end_min"])
        if row["operation"] == "assembly":
            daily[row["day"]].append(row)
    trips, _, delivery, _, _ = match_shipments(inst, tables, started, ended)
    receipts = {name: trips[token[0]]["arrival_min"] for name, token in delivery.items()}
    volumes = {mod.id: inst.module_volume[mod.type] for mod in inst.modules}
    remaining = {mod.id: inst.assembly_at(mod)["effort"] for mod in inst.modules}
    placement = {row["module"]: row for row in tables["placements"]}
    staff = {row["day"]: row["core"] + row["temporary"] for row in tables["staff"]
             if row["operation"] == "assembly"}
    last_day = {mod.id: (ended[mod.id, "assembly"] - 1) // DAY for mod in inst.modules}
    groups = assembly_groups(inst)
    completed, placed = set(), set()
    windows = []
    labour = inst.labour["assembly"]

    def boundary(minute: int) -> dict:
        """Record state knowable at the start of the next working day."""
        settings = {}
        for row in sorted(tables["cuts"], key=lambda cut: cut["end_min"]):
            if row["end_min"] <= minute:
                settings[row["line"]] = row["plate"]
        site = sorted(name for name, release in receipts.items()
                      if release <= minute and name not in completed)
        upstream_stock = {}
        for row in tables["inventory_profile"]:
            if row["minute"] <= minute and (row["balance"] == "plate"
                                            or row["key"] in {"F", "W"}):
                upstream_stock[f"{row['balance']}/{row['key']}"] = row["balance_after"]
        return dict(site_modules=site, site_volume=sum(volumes[name] for name in site),
                    placed_modules=sorted(placed - completed),
                    remaining_effort={name: remaining[name] for name in site},
                    line_setup=settings, upstream_stock=upstream_stock, trucks_in_use=sorted(
                        name for name, trip in trips.items()
                        if trip["start_min"] <= minute < trip["return_end_min"]
                    ))

    for day in range(max(daily) + 1):
        clock = perf_counter()
        offset = DAY * day
        incoming = boundary(offset)
        model = cp.CpModel()
        starts, ends, crew_intervals, crews = {}, {}, [], []
        crane_intervals = defaultdict(list)
        charges = []
        times, changes = [0], [incoming["site_volume"]]
        for name, receipt in receipts.items():
            if offset < receipt <= offset + DAY:
                times.append(receipt - offset)
                changes.append(volumes[name])

        for row in daily.get(day, []):
            name = row["module"]
            duration = row["end_min"] - row["start_min"]
            low = max(labour["open_min"], receipts[name] - offset)
            high = labour["end_min"] - duration
            start = model.new_int_var(low, high, f"{name}_assembly")
            model.add_hint(start, row["start_min"] - offset)
            starts[name], ends[name] = start, start + duration
            crew_intervals.append(model.new_fixed_size_interval_var(start, duration, name))
            crews.append(row["crew"])
            charges.append(labour["overtime"] * row["crew"] * _overtime(
                model, start, duration, labour["regular_end_min"], labour["end_min"],
            ))
            if last_day[name] == day:
                times.append(ends[name])
                changes.append(-volumes[name])
            if name in placement and placement[name]["day"] == day:
                lift = placement[name]
                minutes = lift["end_min"] - lift["start_min"]
                crane = inst.cranes[lift["crane"]]
                model.add(start >= crane["open_min"])
                model.add(start + minutes <= crane["end_min"])
                crane_intervals[lift["crane"]].append(
                    model.new_fixed_size_interval_var(start, minutes, f"{name}_lift"),
                )
                charges.append(crane["overtime"] * _overtime(
                    model, start, minutes, crane["regular_end_min"], crane["end_min"],
                ))

        previous = []
        for (slice_id, _), group in groups.items():
            if previous and inst.policy == "parallel" and previous[0].slice != slice_id:
                previous = []
            for member in group:
                if member.id not in starts:
                    continue
                for predecessor in previous:
                    name = predecessor.id
                    if name not in completed:
                        if name not in ends or last_day[name] != day:
                            model.add_bool_or([])
                        else:
                            model.add(starts[member.id] >= ends[name])
            previous = group
        if crew_intervals:
            model.add_cumulative(crew_intervals, crews, staff[day])
        for intervals in crane_intervals.values():
            model.add_no_overlap(intervals)
        model.add_reservoir_constraint(times, changes, 0, inst.storage["S"]["capacity"])
        cost = sum(charges)
        model.minimize(cost)
        solver = cp.CpSolver()
        solver.parameters.num_workers = workers
        solver.parameters.random_seed = random_seed
        solver.parameters.max_time_in_seconds = seconds_per_window
        status = solver.solve(model)
        status_name = solver.status_name(status)
        used_seed = status not in (cp.FEASIBLE, cp.OPTIMAL)
        if not used_seed:
            model.add(cost <= solver.value(cost))
            model.clear_hints()
            saved_starts = {name: solver.value(start) for name, start in starts.items()}
            for name, start in starts.items():
                model.add_hint(start, saved_starts[name])
            model.minimize(sum(ends.values()))
            retime_status = solver.solve(model)
            if retime_status in (cp.FEASIBLE, cp.OPTIMAL):
                saved_starts = {name: solver.value(start) for name, start in starts.items()}
        else:
            saved_starts = {row["module"]: row["start_min"] - offset
                            for row in daily.get(day, [])}
        for row in daily.get(day, []):
            name = row["module"]
            duration = row["end_min"] - row["start_min"]
            row["start_min"] = offset + saved_starts[name]
            row["end_min"] = row["start_min"] + duration
            remaining[name] = max(0, remaining[name] - row["crew"] * duration)
            if name in placement and placement[name]["day"] == day:
                lift = placement[name]
                duration = lift["end_min"] - lift["start_min"]
                lift.update(start_min=row["start_min"], end_min=row["start_min"] + duration)
                placed.add(name)
            if last_day[name] == day:
                completed.add(name)
        windows.append(dict(
            day=day + 1, status=status_name, used_seed=used_seed,
            variables=len(model.proto.variables), constraints=len(model.proto.constraints),
            elapsed_s=perf_counter() - clock, incoming=incoming,
            outgoing=boundary(offset + DAY),
        ))

    cost = expected[0] - _overtime_charge(inst, seed) + _overtime_charge(inst, tables)
    finish = max(row["end_min"] for row in tables["work"] if row["operation"] == "assembly")
    checked = verify(inst, tables, cost, finish, expected[2])
    if not checked["passed"]:
        raise AssertionError(checked["errors"])
    return tables, dict(verification=checked, windows=windows)
