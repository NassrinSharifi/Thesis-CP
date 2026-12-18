"""Reopen cutting, trucking and assembly together at a clean project boundary."""

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import replace
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

from ortools.sat.python import cp_model as cp

from src.cranes import add_cranes
from src.daily import build_daily
from src.daily_benchmark import case_study_benchmark
from src.instance import DAY, Instance, load_instance, trip_start_windows
from src.inventory import add_inventory
from src.model import BuiltModel, _assembly_order, _work
from src.results import write_json
from src.schedule import Tables, extract, verify
from src.transport import add_transport
from src.warm_start import _match, _transport_hints, load_full_schedule, match_shipments

from .assembly_windows import retime_assembly_windows

FAST_SEED = Path(
    "results/2026-12-10_212649_519386_daily_Structure-Data-v1_makespan/"
    "plans/minute_seed_repair"
)
COST_SEED = Path(
    "results/2026-12-10_221710_254999_daily_Structure-Data-v1_cost/"
    "plans/minute_seed_repair"
)


def _span(minutes: int, offset: int, horizon: int) -> tuple[int, int]:
    """Limit a seed event to its current day or the preceding day."""
    original = (minutes - offset) // DAY
    return max(0, original - 1) * DAY, min(horizon, (original + 1) * DAY)


def _window_instance(
    instance: Instance, tables: Tables, offset: int, days: int,
) -> Instance:
    """Select the uninstalled modules at an empty physical boundary."""
    if any(row["start_min"] < offset < row["end_min"] for row in tables["work"]):
        raise ValueError("A work segment crosses the proposed boundary")
    if any(row["start_min"] < offset < row["return_end_min"] for row in tables["trips"]):
        raise ValueError("A truck is still occupied at the proposed boundary")
    stock = {}
    for row in tables["inventory_profile"]:
        if row["minute"] <= offset:
            stock[row["balance"], row["key"]] = row["balance_after"]
    if any(stock.values()):
        raise ValueError("The chosen boundary has outstanding material inventory")
    suffix = {row["module"] for row in tables["work"]
              if row["operation"] == "assembly" and row["start_min"] >= offset}
    modules = [module for module in instance.modules if module.id in suffix]
    demand = Counter()
    for module in modules:
        demand.update(instance.bom[module.type])
    return replace(instance, days=days, modules=modules, plate_demand=dict(demand),
                   type_demand=dict(Counter(module.type for module in modules)))


def _cuts(
    model: cp.CpModel, local: Instance, seed: Tables, offset: int, parts: dict,
) -> tuple[list[tuple[int, str, int]], dict]:
    """Retime the fixed plate order on each line across eligible shifts."""
    previous, setting = {}, {}
    lines, plates = tuple(local.lines), tuple(local.plate_volume)
    kit_supply = []
    rows = []
    opening, closing = local.cutting["open_min"], local.cutting["end_min"]
    for index, row in enumerate(sorted(seed["cuts"], key=lambda row: row["start_min"])):
        line, plate = row["line"], row["plate"]
        last = setting.get(line)
        setting[line] = plate
        if row["start_min"] < offset:
            continue
        duration = local.cutting["cut_min"] + (
            local.cutting["initial_setup_min"] if last is None else
            local.cutting["changeover_min"] if last != plate else 0
        )
        lo, hi = _span(row["start_min"], offset, local.horizon)
        first_day, last_day = lo // DAY, (hi - 1) // DAY
        day = model.new_int_var(first_day, last_day, f"day_{index}")
        start = model.new_int_var(lo + opening, hi - DAY + closing - duration,
                                  f"cut_{index}")
        end = model.new_int_var(lo + opening + duration, hi - DAY + closing,
                                f"cut_end_{index}")
        model.add(end == start + duration)
        model.add(start >= DAY * day + opening)
        model.add(end <= DAY * day + closing)
        if line in previous:
            model.add(start >= previous[line])
        previous[line] = end
        hint = max(lo + opening, min(row["start_min"] - offset, hi - DAY + closing - duration))
        model.add_hint(start, hint)
        kit_supply.append((row["end_min"], plate, index))
        rows.append((index, dict(day=day, start=start, end=end,
                                 line=model.new_constant(lines.index(line)),
                                 plate=model.new_constant(plates.index(plate)))))
    parts.update(cutting_sequence=[row for _, row in rows], cutting_lines=lines,
                 cutting_types=plates)
    return kit_supply, dict(rows)


def build_tail(
    instance: Instance, seed: Tables, *, prefix_days: int, deadline_days: int,
    reopen_levels: int = 0, reroute: bool = False,
) -> tuple[Instance, BuiltModel]:
    """Build a bounded incumbent neighborhood with exact minute physics.

    The seed's per-line plate order, kit matches, route and manifests remain
    fixed by default. Cut/trip dates and minute times, welds and assembly can
    move. With reopened levels, cargo feeding those levels can change trips
    on the same route, and those trips can start one additional day earlier.
    With reroute, C7–C8 choose all tail trips and routes, and labour may
    move anywhere in the suffix. Cut sequences and kit matches remain fixed.
    """
    if not 0 <= prefix_days < deadline_days <= instance.days:
        raise ValueError("The deadline must follow the prefix within the planning horizon")
    if reopen_levels < 0:
        raise ValueError("The number of reopened installation levels cannot be negative")
    if reroute and reopen_levels:
        raise ValueError("Choose either selected manifest changes or full tail routing")
    offset = prefix_days * DAY
    local = _window_instance(instance, seed, offset, deadline_days - prefix_days)
    model = cp.CpModel()
    parts = {}
    supply, cuts = _cuts(model, local, seed, offset, parts)
    activity = defaultdict(list)
    for row in seed["work"]:
        activity[row["module"], row["operation"]].append(row)
    first = {key: min(row["start_min"] for row in rows) for key, rows in activity.items()}
    last = {key: max(row["end_min"] for row in rows) for key, rows in activity.items()}
    trips, loads, delivery, origins, weld_source = match_shipments(instance, seed, first, last)
    levels = sorted({(m.slice, m.level) for m in local.modules})
    terminal = set(levels[-reopen_levels:]) if reopen_levels else set()
    open_trips = {
        token[m.id][0] for m in local.modules if (m.slice, m.level) in terminal
        for token in (origins, delivery)
    }
    kit_types = {
        module.id: [plate for plate, count in local.bom[module.type].items()
                    for _ in range(count)]
        for module in local.modules
    }
    used = _match(supply, [(first[weld_source[name], "weld"], plate, (name, index))
                          for name, types in kit_types.items()
                          for index, plate in enumerate(types)])
    parts["plate_kits"] = {
        name: [(plate, cuts[used[name, index]]["end"])
               for index, plate in enumerate(types)]
        for name, types in kit_types.items()
    }
    if reroute:
        built = _finish_tail(model, local, parts, seed, weld_source, offset, {})
        tail_trips = {name for name, trip in trips.items() if trip["start_min"] >= offset}
        if all(trips[name]["arrival_min"] <= offset + local.horizon for name in tail_trips):
            tail_tables = {
                "trips": [
                    {key: value - offset if key.endswith("_min") else value
                     for key, value in trip.items()}
                    for name, trip in trips.items() if name in tail_trips
                ],
                "cargo": [row for row in seed["cargo"] if row["trip"] in tail_trips],
            }
            _transport_hints(built, local, tail_tables,
                             {key: value - offset for key, value in first.items()},
                             {key: value - offset for key, value in last.items()})
        return local, built
    route_domains = {route: trip_start_windows(local, route) for route in local.routes}
    fleet = defaultdict(list)
    scheduled, trip_parts, trip_keys = {}, {}, {}
    for index, (name, trip) in enumerate(trips.items()):
        start_min = trip["start_min"]
        if start_min < offset:
            continue
        route = trip["route"]
        times = local.routes[route]
        forward = times["load_min"] + times["travel_min"] + times["unload_min"]
        cycle = forward + times["return_min"]
        lo, hi = _span(start_min, offset, local.horizon)
        if name in open_trips:
            lo = max(0, lo - DAY)
        choices = [(max(a, lo), min(b, hi - 1)) for a, b in route_domains[route]
                   if max(a, lo) <= min(b, hi - 1)]
        if not choices:
            model.add_bool_or([])
            choices = [(0, 0)]
        start = model.new_int_var_from_domain(cp.Domain.from_intervals(choices), f"{name}_start")
        arrival = model.new_int_var(0, local.horizon, f"{name}_arrival")
        returned = model.new_int_var(0, local.horizon + times["return_min"], f"{name}_return")
        model.add(arrival == start + forward)
        model.add(returned == start + cycle)
        if any(a <= start_min - offset <= b for a, b in choices):
            model.add_hint(start, start_min - offset)
        fleet[route].append(model.new_fixed_size_interval_var(start, cycle, name))
        scheduled[name] = start, arrival
        trip_keys[name] = route, index
        trip_parts[route, index] = dict(active=True, start=start, arrival=arrival, end=returned,
                                        counts=Counter(loads[name]))
    for route, intervals in fleet.items():
        model.add_cumulative(intervals, [1] * len(intervals), local.routes[route]["trucks"])
    parts["trips"] = trip_parts

    assigned_legs = _tail_manifests(
        model, local, parts, open_trips, origins, delivery, scheduled, trip_keys,
    )

    windows, shipments = {}, {}
    for module in local.modules:
        name = module.id
        factory_trip, site_trip = origins[name][0], delivery[name][0]
        via = trips[site_trip]["route"] == "WS"
        load, warehouse_in = assigned_legs.get((name, factory_trip), scheduled[factory_trip])
        warehouse_out, received = assigned_legs.get((name, site_trip), scheduled[site_trip])
        if via:
            model.add(warehouse_in <= warehouse_out)
        shipments[name] = (load, received, model.new_constant(int(via)),
                           warehouse_in if via else None, warehouse_out if via else None)
        for operation, owner in (("assembly", name), ("weld", weld_source[name])):
            lo, _ = _span(first[owner, operation], offset, local.horizon)
            _, hi = _span(last[owner, operation] - 1, offset, local.horizon)
            windows[name, operation] = lo, hi
    parts["shipments"] = shipments
    parts["first_delivery"] = model.new_int_var(0, local.horizon, "first_site_delivery")
    model.add_min_equality(parts["first_delivery"], [row[1] for row in shipments.values()])
    return local, _finish_tail(model, local, parts, seed, weld_source, offset, windows)


def _finish_tail(
    model: cp.CpModel, local: Instance, parts: dict, seed: Tables,
    weld_source: dict, offset: int, windows: dict,
) -> BuiltModel:
    """Attach C1–C4 and C9–C10 to fixed manifests or fresh C7–C8 decisions."""
    finish = model.new_int_var(1, local.horizon, "completion")
    costs = _work(model, local, parts, finish, None, windows)
    _assembly_order(model, local, parts, finish)
    costs.extend(add_cranes(model, local, parts))
    if "shipments" not in parts:
        costs.extend(add_transport(model, local, parts))
    for name, (load, received, _, _, _) in parts["shipments"].items():
        weld_start, weld_end = parts["endpoints"][name, "weld"]
        for _, cut in parts["plate_kits"][name]:
            model.add(weld_start >= cut)
        model.add(load >= weld_end)
        model.add(parts["endpoints"][name, "assembly"][0] >= received)
    for row in seed["staff"]:
        if row["day"] == 0:
            model.add(parts["staff"][row["operation"], 0][0] == row["core"])
    for row in seed["crane_contracts"]:
        if row["contracted"]:
            model.add(parts["contracted"][row["crane"]] == 1)
    seed_work = {(row["module"], row["operation"], row["day"]): row for row in seed["work"]}
    for (name, op, day), entry in parts["work"].items():
        owner = weld_source[name] if op == "weld" else name
        row = seed_work.get((owner, op, day + offset // DAY))
        if row is not None:
            for variable, value in (("start", row["start_min"] - offset),
                                    ("end", row["end_min"] - offset), ("crew", row["crew"])):
                model.add_hint(entry[variable], value)
    # Storage uses the existing interval encoding. Cost is recomputed by full
    # replay after splicing; this solve searches for a deadline witness.
    add_inventory(model, local, parts)
    return BuiltModel(model, parts, cp.LinearExpr.sum(costs), finish)


def _tail_manifests(
    model: cp.CpModel, local: Instance, parts: dict, open_trips: set[str],
    origins: dict, delivery: dict, scheduled: dict, trip_keys: dict,
) -> dict:
    """Reassign complete modules among selected trips on the same route (C7–C10)."""
    legs = defaultdict(dict)
    for module in local.modules:
        for name in sorted({origins[module.id][0], delivery[module.id][0]} & open_trips):
            legs[trip_keys[name][0]][module.id] = name
    module_types = {module.id: module.type for module in local.modules}
    endpoints = {}
    for route, seed_assignments in legs.items():
        names = [name for name, key in trip_keys.items()
                 if name in open_trips and key[0] == route]
        if len(names) < 2:
            continue
        pick = defaultdict(list)
        payload = defaultdict(list)
        for mid, original in seed_assignments.items():
            module_type = module_types[mid]
            load = model.new_int_var(0, local.horizon, f"{mid}_{route}_tail_load")
            arrival = model.new_int_var(0, local.horizon, f"{mid}_{route}_tail_arrival")
            choices = []
            for name in names:
                chosen = model.new_bool_var(f"{mid}_{name}_tail_cargo")
                choices.append(chosen)
                pick[name, module_type].append(chosen)
                payload[name].append(local.module_volume[module_type] * chosen)
                start, end = scheduled[name]
                model.add(load == start).only_enforce_if(chosen)
                model.add(arrival == end).only_enforce_if(chosen)
                model.add_hint(chosen, int(name == original))
            model.add_exactly_one(choices)
            endpoints[mid, original] = load, arrival
        types = sorted({kind for _, kind in pick})
        for name in names:
            model.add_linear_constraint(sum(payload[name]), 1, local.truck_capacity)
            counts = {}
            for kind in types:
                assigned = pick[name, kind]
                count = model.new_int_var(0, len(assigned), f"{name}_{kind}_tail_count")
                model.add(count == sum(assigned))
                counts[kind] = count
            parts["trips"][trip_keys[name]]["counts"] = counts
    return endpoints


def _combine(seed: Tables, tail: Tables, offset: int, instance: Instance) -> Tables:
    """Splice the new tail and preserve time, cargo identity and payroll."""
    tables = {"modules": deepcopy(seed["modules"])}
    retained = {row["trip"] for row in seed["trips"] if row["start_min"] < offset}
    taken = retained.copy()
    trip_ids = {}
    for row in tail["trips"]:
        original = row["trip"]
        label = f"tail-{original}"
        while label in taken:
            label = f"tail-{label}"
        trip_ids[original] = label
        taken.add(label)
    for name in ("work", "cuts", "placements", "staff", "trips"):
        entries = [row.copy() for row in seed[name]
                   if (row["day"] * DAY if name == "staff" else row["start_min"]) < offset]
        for row in tail[name]:
            new = {key: (value + offset if key.endswith("_min") else
                         value + offset // DAY if key == "day" else value)
                   for key, value in row.items()}
            if name == "trips":
                new["trip"] = trip_ids[row["trip"]]
            entries.append(new)
        tables[name] = entries
    tables["cargo"] = [row.copy() for row in seed["cargo"] if row["trip"] in retained]
    tables["cargo"].extend(row | {"trip": trip_ids[row["trip"]]} for row in tail["cargo"])
    tables["crane_contracts"] = deepcopy(tail["crane_contracts"])
    core = {row["operation"]: row["core"] for row in tables["staff"] if not row["day"]}
    paid_rows = {(row["operation"], row["day"]) for row in tables["staff"]}
    tables["staff"].extend(dict(operation=op, day=day, core=count, temporary=0)
                           for op, count in core.items() for day in range(instance.days)
                           if (op, day) not in paid_rows)
    return tables


def run_deadline_tail(
    root: Path = Path("."), *, prefix_days: int = 6, deadline_days: int = 11,
    seconds: float = 65, workers: int = 4,
) -> Path:
    """Replay the published seeds, then run one compact case-study deadline check."""
    settings = case_study_benchmark("makespan")
    inst = load_instance(*(root / path for path in (
        settings.structure, settings.production, settings.logistics,
    )), settings.policy)
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_case_study_tail_deadline"
    folder.mkdir()
    baselines = {}
    for label, path in (("earliest", FAST_SEED), ("lowest_cost_by_day_12", COST_SEED)):
        tables, values = load_full_schedule(root / path)
        replay = verify(inst, tables, *values)
        if not replay["passed"]:
            raise ValueError(replay["errors"])
        baselines[label] = replay | {"source": path.as_posix()}
    seed, values = load_full_schedule(root / FAST_SEED)
    verify(inst, seed, *values)
    local, built = build_tail(inst, seed, prefix_days=prefix_days, deadline_days=deadline_days)
    solver = cp.CpSolver()
    solver.parameters.num_workers = workers
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.cp_model_probing_level = 0
    (folder / "logs").mkdir()
    with (folder / "logs" / "tail.log").open("w", encoding="utf-8") as stream:
        solver.parameters.log_search_progress = True
        solver.parameters.log_to_stdout = False
        solver.log_callback = lambda line: stream.write(line.rstrip() + "\n") if line.strip() else None
        status = solver.solve(built.model)
    report = dict(status=solver.status_name(status), budget_s=seconds,
                  solver_s=solver.wall_time, workers=workers, seed=0,
                  prefix_days=prefix_days, deadline_days=deadline_days,
                  tail_modules=len(local.modules), baselines=baselines,
                  variables=len(built.model.proto.variables),
                  constraints=len(built.model.proto.constraints),
                  scope="fixed prefix, plate order, kit matches, routes and cargo")
    if status in (cp.FEASIBLE, cp.OPTIMAL):
        tables = _combine(seed, extract(local, built, solver), prefix_days * DAY, inst)
        finish = max(row["end_min"] for row in tables["work"] if row["operation"] == "assembly")
        first = min(row["arrival_min"] for row in tables["trips"] if row["route"] in {"FS", "WS"})
        priced = verify(inst, tables, None, finish, first)
        replay = verify(inst, tables, priced["total_cost_cu"], finish, first)
        if not replay["passed"] or finish > deadline_days * DAY:
            raise AssertionError(replay["errors"])
        report["verification"] = replay
        write_json(folder / "schedule.json", tables)
    write_json(folder / "summary.json", report)
    return folder


def _price_staff(
    instance: Instance, tables: Tables, before: dict,
) -> tuple[dict, dict]:
    """Find the cheapest feasible staffing for the fixed minute timetable."""
    paid = (before["completion_min"] + DAY - 1) // DAY
    transitions = defaultdict(Counter)
    for row in tables["work"]:
        delta = transitions[row["operation"], row["day"]]
        delta[row["start_min"]] += row["crew"]
        delta[row["end_min"]] -= row["crew"]
    staff = {(row["operation"], row["day"]): row for row in tables["staff"]}
    new_cost = before["total_cost_cu"]
    decisions = {}
    for operation, rates in instance.labour.items():
        peaks = []
        for day in range(paid):
            in_use = peak = 0
            for _, change in sorted(transitions[operation, day].items()):
                in_use += change
                peak = max(peak, in_use)
            peaks.append(peak)
        old_hires = staff[operation, 0]["core"]
        old_cost = old_hires * (rates["hire"] + paid * rates["regular"])
        old_cost += rates["temp"] * sum(staff[operation, day]["temporary"]
                                        for day in range(paid))
        options = []
        for core in range(rates["core_limit"] + 1):
            temporary = [max(0, peak - core) for peak in peaks]
            if max(temporary) <= rates["temp_limit"]:
                cost = core * (rates["hire"] + paid * rates["regular"])
                cost += rates["temp"] * sum(temporary)
                options.append((cost, core, temporary))
        cost, core, temporary = min(options)
        new_cost += cost - old_cost
        for day in range(instance.days):
            staff[operation, day].update(
                core=core, temporary=temporary[day] if day < paid else 0,
            )
        decisions[operation] = dict(core=core, temporary_by_day=temporary,
                                    peak_by_day=peaks, savings_cu=old_cost - cost)
    checked = verify(instance, tables, new_cost, before["completion_min"],
                     before["first_site_delivery_min"])
    if not checked["passed"]:
        raise AssertionError(checked["errors"])
    return checked, decisions


def run_case_study_closeout(
    root: Path = Path("."), *, workers: int = 4, retimed_from: Path | None = None,
) -> Path:
    """Reverify the reference and select a schedule for the 12-day deadline."""
    settings = case_study_benchmark("makespan")
    inst = load_instance(*(root / path for path in (
        settings.structure, settings.production, settings.logistics,
    )), settings.policy)
    baselines = {}
    for label, path in (("earliest", FAST_SEED), ("lowest_cost_by_day_12", COST_SEED)):
        tables, values = load_full_schedule(root / path)
        replay = verify(inst, tables, *values)
        if not replay["passed"]:
            raise ValueError(replay["errors"])
        baselines[label] = replay | {"source": path.as_posix()}
    tables, values = load_full_schedule(root / COST_SEED)
    if retimed_from is None:
        revised, result = retime_assembly_windows(
            inst, tables, values, seconds_per_window=2, workers=workers, random_seed=0,
        )
    else:
        revised = json.loads((retimed_from / "schedule.json").read_text(encoding="utf-8"))
        artifact = json.loads((retimed_from / "summary.json").read_text(encoding="utf-8"))
        result = artifact["retimed"]
        before = result["verification"]
        audit = verify(inst, revised, before["total_cost_cu"], before["completion_min"],
                       before["first_site_delivery_min"])
        if not audit["passed"]:
            raise ValueError(audit["errors"])
    retimed_cost = result["verification"]["total_cost_cu"]
    result["verification"], staffing = _price_staff(inst, revised, result["verification"])
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_case_study_verified_schedule"
    folder.mkdir()
    checked = result["verification"]
    if checked["completion_min"] > 12 * DAY or checked["total_cost_cu"] > values[0]:
        raise AssertionError("Retimed witness regressed on the deadline or cost")
    write_json(folder / "summary.json", dict(
        baselines=baselines, retimed=result, deadline_days=12,
        assembly_only_cost_cu=retimed_cost, staffing=staffing,
        workers=workers, seed=0, seconds_per_window=2, currency_quantum=inst.currency_quantum,
    ))
    write_json(folder / "schedule.json", {
        name: rows for name, rows in revised.items()
        if name in {"modules", "cuts", "work", "staff", "crane_contracts",
                    "placements", "trips", "cargo", "costs", "midnight_stock"}
    })
    return folder


def run_daily_deadline(
    root: Path = Path("."), *, days: int = 11, seconds: float = 45, workers: int = 4,
) -> Path:
    """Test the global daily relaxation for a completion deadline."""
    settings = case_study_benchmark("makespan")
    instance = load_instance(*(root / path for path in (
        settings.structure, settings.production, settings.logistics,
    )), settings.policy)
    daily = build_daily(instance, "makespan", days * DAY)
    daily.model.clear_objective()
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_case_{days}_day_bound"
    (folder / "logs").mkdir(parents=True)
    solver = cp.CpSolver()
    solver.parameters.num_workers = workers
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.cp_model_probing_level = 0
    solver.parameters.max_presolve_iterations = 1
    with (folder / "logs" / "solver.log").open("w", encoding="utf-8") as stream:
        solver.parameters.log_search_progress = True
        solver.parameters.log_to_stdout = False
        solver.log_callback = lambda line: stream.write(line.rstrip() + "\n") if line.strip() else None
        status = solver.solve(daily.model)
    report = dict(status=solver.status_name(status), deadline_days=days,
                  variables=len(daily.model.proto.variables),
                  constraints=len(daily.model.proto.constraints), wall_time=solver.wall_time,
                  floors=daily.floors, workers=workers, seed=0, time_limit_s=seconds)
    if status in (cp.OPTIMAL, cp.FEASIBLE):
        report["relaxed_finish_min"] = solver.value(daily.finish)
        write_json(folder / "daily_plan.json", [
            [list(key), solver.value(variable)] for key, variable in daily.decisions.items()
            if solver.value(variable)
        ])
    write_json(folder / "summary.json", report)
    return folder
