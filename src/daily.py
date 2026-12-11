"""Daily CP-SAT projection of C1–C12. See formulation section Daily planning."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from ortools.sat.python import cp_model as cp

from .day_planning.checkpoints import add_checkpoints
from .instance import DAY, ROUTES, Instance, trip_start_windows
from .model import _objective_floors
from .schedule import Tables
from .work_windows import WorkCalendar, assembly_groups, group_work_minutes, work_windows


@dataclass
class DailyModel:
    """Daily projection with variables for extracting or hinting a plan."""

    model: cp.CpModel
    finish: cp.IntVar
    cost: cp.LinearExpr
    decisions: dict[tuple, cp.IntVar]
    floors: dict[str, int]


def event_day(minute: int) -> int:
    """Assign midnight events to the balance closed at that midnight (C11)."""
    return max(0, minute - 1) // DAY


def _cohorts(inst: Instance) -> dict:
    """Group welds by type and assemblies by type within each slice-level."""
    cohorts = defaultdict(list)
    for mod in inst.modules:
        cohorts["weld", mod.type].append(mod)
        cohorts["assembly", mod.slice, mod.level, mod.type].append(mod)
    return dict(cohorts)


def _project_trips(
    inst: Instance, limit: int, days: range, integer, model: cp.CpModel, prices: list,
) -> tuple[dict, dict, dict]:
    """Project C7–C8 to window arcs, manifest loads and fleet energy."""
    receives, sends, route_arcs = defaultdict(list), defaultdict(list), {}
    n = len(inst.modules)
    for route, (origin, destination) in ROUTES.items():
        data = inst.routes[route]
        if not data["trucks"]:
            continue
        forward = data["load_min"] + data["travel_min"] + data["unload_min"]
        cycle = forward + data["return_min"]
        arcs = defaultdict(list)
        for lo, hi in trip_start_windows(inst, route):
            hi = min(hi, limit - forward)
            while lo <= hi:
                source, target = event_day(lo), event_day(lo + forward)
                right = min(hi, (source + 1) * DAY, (target + 1) * DAY - forward)
                arcs[source, target].append((lo, right))
                lo = right + 1
        energy, departures = defaultdict(list), defaultdict(list)
        cap = inst.truck_capacity
        for location in (origin, destination):
            if location in {"F", "S"}:
                cap = min(cap, inst.storage[location]["capacity"])
        for (source, target), windows in arcs.items():
            route_arcs[route, source, target] = windows
            lo, hi = windows[0][0], windows[-1][1]
            ceiling = min(n, data["trucks"] * (1 + (hi - lo) // cycle))
            count = integer(("trips", route, source, target), 0, ceiling)
            departures[source].append((lo, hi, count))
            prices.append(data["price"] * count)
            cargo = []
            for kind, demand in inst.type_demand.items():
                if inst.module_volume[kind] > cap:
                    continue
                qty = integer(("cargo", route, source, target, kind), 0, demand)
                cargo.append((inst.module_volume[kind], qty))
                sends[origin, kind, source].append(qty)
                receives[destination, kind, target].append(qty)
            model.add(sum(qty for _, qty in cargo) >= count)
            model.add(sum(volume * qty for volume, qty in cargo) <= cap * count)
            # Threshold dual bounds account for indivisible large modules.
            for per_load in {cap // volume for volume, _ in cargo}:
                if per_load < n:
                    model.add(sum(qty for volume, qty in cargo
                                  if (per_load + 1) * volume > cap) <= per_load * count)
            for day in days:
                left, right = day * DAY, (day + 1) * DAY
                overlap = min(max(0, min(start + cycle, right) - max(start, left))
                              for start in (lo, hi))
                if overlap:
                    energy[day].append(overlap * count)
        for entries in departures.values():
            lo = min(left for left, _, _ in entries)
            hi = max(right for _, right, _ in entries)
            model.add(sum(count for _, _, count in entries)
                      <= data["trucks"] * (1 + (hi - lo) // cycle))
        for usage in energy.values():
            model.add(sum(usage) <= DAY * data["trucks"])
    return receives, sends, route_arcs


def _daily_cuts(inst: Instance, days: range, integer, model: cp.CpModel, prices: list) -> dict:
    """Relax C5–C6 with first-use and distinct-type setup workloads."""
    shift = inst.cutting
    full = shift["end_min"] - shift["open_min"]
    regular = shift["regular_end_min"] - shift["open_min"]
    cut, distinct, introductions = {}, defaultdict(list), defaultdict(list)
    for plate, demand in inst.plate_demand.items():
        prior = remaining = 0
        for day in days:
            qty = integer(("cut", plate, day), 0, demand)
            cut[plate, day] = qty
            used = model.new_bool_var(f"cut_type_{plate}_{day}")
            model.add(qty >= used)
            model.add(qty <= demand * used)
            seen = model.new_bool_var(f"seen_type_{plate}_{day}")
            model.add_max_equality(seen, [used, prior])
            distinct[day].append(used)
            introductions[day].append(seen - prior)
            remaining += qty
            prior = seen
        model.add(remaining == demand)
    seen_line = dict.fromkeys(inst.lines, 0)
    for day in days:
        minutes, active, first = [], [], []
        for line, rates in inst.lines.items():
            used = model.new_bool_var(f"use_line_{line}_{day}")
            ever = model.new_bool_var(f"seen_line_{line}_{day}")
            model.add_max_equality(ever, [used, seen_line[line]])
            first.append(ever - seen_line[line])
            seen_line[line] = ever
            active.append(used)
            load = model.new_int_var(0, full, f"line_minutes_{line}_{day}")
            model.add(load <= full * used)
            overtime = model.new_int_var(0, full - regular, f"line_ot_{line}_{day}")
            model.add(overtime >= load - regular * used)
            prices.extend((used * rates["daily"], load * rates["operating"],
                           overtime * rates["overtime"]))
            minutes.append(load)
        changes = model.new_int_var(0, len(inst.plate_demand), f"line_changes_{day}")
        model.add(changes >= sum(distinct[day]) - sum(active))
        model.add(changes + sum(first) >= sum(introductions[day]))
        # Activation may carry a setting prepared on any earlier day.
        model.add(sum(active) <= sum(cut[plate, day] for plate in inst.plate_demand))
        model.add(sum(minutes) >= shift["cut_min"] * sum(cut[p, day] for p in inst.plate_demand)
                  + shift["initial_setup_min"] * sum(first)
                  + shift["changeover_min"] * changes)
    return cut


def _daily_stocks(
    inst: Instance, days: range, model: cp.CpModel, prices: list, cuts: dict,
    releases: dict, completions: dict, receives: dict, sends: dict,
) -> None:
    """Project C10–C11 by type and site assembly/WIP volume at midnight."""
    bom = defaultdict(list)
    for kind, recipe in inst.bom.items():
        if kind in inst.type_demand:
            for plate, amount in recipe.items():
                bom[plate].append((kind, amount))
    plate_stock, stock = {}, {}
    for day in days:
        volume = defaultdict(list)
        for plate, n in inst.plate_demand.items():
            available = model.new_int_var(0, n, f"plate_stock_{plate}_{day}")
            model.add(available == plate_stock.get(plate, 0) + cuts[plate, day] - sum(
                amount * sum(releases["weld", kind, day]) for kind, amount in bom[plate]
            ))
            plate_stock[plate] = available
            volume["F"].append(inst.plate_volume[plate] * available)
        for kind, n in inst.type_demand.items():
            weld_start = sum(releases["weld", kind, day])
            weld_end = sum(completions["weld", kind, day])
            as_start = sum(releases["assembly", kind, day])
            as_end = sum(completions["assembly", kind, day])
            fw = sum(sends["F", kind, day])
            ws = sum(sends["W", kind, day])
            wd = sum(receives["W", kind, day])
            sd = sum(receives["S", kind, day])
            for key, delta, location in (
                ("weld_wip", weld_start - weld_end, "F"), ("F", weld_end - fw, "F"),
                ("W", wd - ws, "W"), ("S", sd - as_start, "S"),
                ("assembly_wip", as_start - as_end, "S"),
            ):
                on_hand = model.new_int_var(0, n if day != days[-1] else 0,
                                            f"stock_{key}_{kind}_{day}")
                model.add(on_hand == stock.get((key, kind), 0) + delta)
                stock[key, kind] = on_hand
                volume[location].append(inst.module_volume[kind] * on_hand)
        for loc, data in inst.storage.items():
            occupied = model.new_int_var(0, data["capacity"], f"volume_{loc}_{day}")
            model.add(occupied == sum(volume[loc]))
            prices.append(occupied * data["holding"])


def build_daily(
    inst: Instance, objective: str, finish_limit: int | None = None, *,
    checkpoints: tuple[int, ...] = (), terminal_weld_bound: bool = True,
) -> DailyModel:
    """Build a relaxation of the reviewed minute model for either objective.

    All stocks close after midnight events. Staffing, work and cutting
    capacity use calendar days. Starts at midnight are split out explicitly.
    Every minute solution projects at the same finish and no greater cost.
    Optional within-day minutes activate the checkpoint relaxation (R30–R34).
    The final day's new welds must fit before factory loading closes (R35).
    """
    if objective not in {"makespan", "cost"}:
        raise ValueError(f"Unknown objective {objective!r}")
    limit = inst.horizon if finish_limit is None else finish_limit
    if not 1 <= limit <= inst.horizon:
        raise ValueError("Completion deadline must fall within the planning horizon")
    days = range(event_day(limit) + 1)
    model = cp.CpModel()
    decisions: dict[tuple, cp.IntVar] = {}
    prices: list = []

    def integer(key: tuple, low: int, high: int) -> cp.IntVar:
        """Register a decision for hinting and daily plan extraction."""
        var = model.new_int_var(low, high, "_".join(map(str, key)))
        decisions[key] = var
        return var

    windows, release = work_windows(inst, limit, placement_ramp=True)
    cost_floor, time_floor = _objective_floors(inst, limit)
    time_floor = max(time_floor, release)
    finish = integer(("finish",), 1, limit)
    model.add(finish >= time_floor)
    groups = assembly_groups(inst)
    lengths = {key: group_work_minutes(inst, members, placement_ramp=True)
               for key, members in groups.items()}
    ashift = inst.labour["assembly"]
    calendar = WorkCalendar(ashift["open_min"], ashift["end_min"])
    horizon_work = calendar.elapsed(limit)
    finish_work = model.new_int_var(1, max(1, horizon_work), "working_finish")
    final_day = model.new_int_var(0, days[-1], "final_day")
    model.add_division_equality(final_day, finish_work - 1, calendar.length)
    model.add(finish == finish_work + calendar.opening + (DAY - calendar.length) * final_day)
    level_start, level_end, previous = {}, {}, None
    for key, members in groups.items():
        first = min(calendar.elapsed(windows[m.id, "assembly"][0]) for m in members)
        last = max(calendar.elapsed(max(0, windows[m.id, "assembly"][1])) for m in members)
        start = integer(("level_start", *key), 0, horizon_work)
        end = integer(("level_end", *key), 0, horizon_work)
        model.add(start >= first)
        model.add(end <= last)
        model.add(end - start >= lengths[key])
        if previous and (inst.policy == "sequential" or previous[0] == key[0]):
            model.add(start >= level_end[previous])
        level_start[key], level_end[key], previous = start, end, key
    model.add_max_equality(finish_work, list(level_end.values()))

    releases, completions = defaultdict(list), defaultdict(list)
    work, group_work, crane_minutes = defaultdict(list), defaultdict(list), defaultdict(list)
    terminal_welds = defaultdict(list)
    terminal_window = terminal_weld_window(inst) if terminal_weld_bound else 0
    contracts = {key: integer(("contract", key), 0, 1) for key in inst.cranes}
    model.add(sum(contracts.values()) <= inst.crane_limit)
    for key, crane in inst.cranes.items():
        if inst.fixed_cranes:
            model.add(contracts[key] == crane["fixed"])
        prices.append(crane["contract"] * contracts[key])

    cohorts = _cohorts(inst)
    for cohort, members in cohorts.items():
        op, kind = cohort[0], cohort[-1]
        group = cohort[1:3]
        sample = members[0]
        band, tariff = inst.bands[sample.band], inst.labour[op]
        assembly = inst.assembly_at(sample)
        effort = band["weld_person_min"] if op == "weld" else assembly["effort"]
        placement = assembly["placement"] if op == "assembly" else 0
        eligible = [key for key, crane in inst.cranes.items()
                    if crane["lift"] >= inst.module_volume[kind] and placement <=
                    min(crane["end_min"], tariff["end_min"]) -
                    max(crane["open_min"], tariff["open_min"])]
        n = len(members)
        first = min(windows[m.id, op][0] for m in members)
        last = max(windows[m.id, op][1] for m in members)
        started = ended = credit = 0
        for day in days:
            offset = day * DAY
            lo = max(first, offset + tariff["open_min"])
            hi = min(last, offset + tariff["end_min"])
            allowed = n if lo < hi else 0
            start = integer(("start", *cohort, day), 0, allowed) if allowed else 0
            end = integer(("end", *cohort, day), 0, allowed) if allowed else 0
            load = integer(("effort", *cohort, day), 0, effort * allowed) if allowed else 0
            if allowed and day and lo == offset:
                midnight = integer(("midnight_start", *cohort, day), 0, allowed)
                model.add(midnight <= start)
                releases[op, kind, day - 1].append(midnight)
                releases[op, kind, day].append(start - midnight)
            else:
                releases[op, kind, day].append(start)
            completions[op, kind, day].append(end)
            if not allowed:
                continue
            begun = model.new_int_var(0, n, f"begun_{cohort}_{day}")
            done = model.new_int_var(0, n, f"done_{cohort}_{day}")
            worked = model.new_int_var(0, n * effort, f"worked_{cohort}_{day}")
            model.add(begun == started + start)
            model.add(done == ended + end)
            model.add(worked == credit + load)
            model.add(worked >= effort * done)
            # Every unfinished operation still needs at least one credited
            # person-minute in a later workday (C1–C3).
            model.add(worked <= effort * begun - (begun - done))
            model.add(load <= min(effort, (hi - lo) * band[f"{op}_crew_limit"])
                      * (begun - ended))
            model.add(load >= start)
            model.add(load >= end)
            started, ended, credit = begun, done, worked
            work[op, day].append(load)
            if terminal_weld_bound and op == "weld":
                terminal_welds[day].append(effort * start)
            if op == "assembly":
                group_work[group, day].append(load)
                if placement:
                    choices = []
                    for key in eligible:
                        jobs = integer(("placement", key, *cohort, day), 0, n)
                        crane_minutes[key, day].append(placement * jobs)
                        choices.append(jobs)
                    model.add(sum(choices) == start)
                    model.add(load >= placement * start)
        model.add(started == n)
        model.add(ended == n)

    for (group, day), loads in group_work.items():
        lo, hi = day * calendar.length, (day + 1) * calendar.length
        begin = model.new_int_var(lo, max(lo, horizon_work), f"available_start_{group}_{day}")
        end = model.new_int_var(0, hi, f"available_end_{group}_{day}")
        available = model.new_int_var(0, calendar.length, f"available_{group}_{day}")
        model.add_max_equality(begin, [level_start[group], lo])
        model.add_min_equality(end, [level_end[group], hi])
        model.add_max_equality(available, [0, end - begin])
        model.add(sum(loads) <= (ashift["core_limit"] + ashift["temp_limit"]) * available)

    paid = {day: model.new_bool_var(f"paid_{day}") for day in days}
    for day, flag in paid.items():
        model.add(final_day >= day).only_enforce_if(flag)
        model.add(final_day < day).only_enforce_if(~flag)
    for op, tariff in inst.labour.items():
        core = integer(("core", op), 0, tariff["core_limit"])
        prices.append(core * tariff["hire"])
        shift = tariff["end_min"] - tariff["open_min"]
        regular = tariff["regular_end_min"] - tariff["open_min"]
        for day in days:
            temp = integer(("temp", op, day), 0, tariff["temp_limit"])
            core_paid = model.new_int_var(0, tariff["core_limit"], f"paid_core_{op}_{day}")
            model.add(core_paid == core).only_enforce_if(paid[day])
            model.add(core_paid == 0).only_enforce_if(~paid[day])
            model.add(temp == 0).only_enforce_if(~paid[day])
            pool = core_paid + temp
            load = sum(work[op, day])
            overtime = model.new_int_var(0, (shift - regular) *
                                         (tariff["core_limit"] + tariff["temp_limit"]),
                                         f"labour_ot_{op}_{day}")
            model.add(load <= shift * pool)
            if terminal_weld_bound and op == "weld":
                last = [paid[day]]
                if day != days[-1]:
                    last.append(~paid[day + 1])
                model.add(sum(terminal_welds[day]) <= terminal_window * pool).only_enforce_if(last)
            model.add(overtime >= load - regular * pool)
            prices.extend((core_paid * tariff["regular"], temp * tariff["temp"],
                           overtime * tariff["overtime"]))

    for (key, day), minutes in crane_minutes.items():
        crane = inst.cranes[key]
        left = max(crane["open_min"], ashift["open_min"])
        shift = min(crane["end_min"], ashift["end_min"]) - left
        regular = max(0, min(crane["regular_end_min"], ashift["end_min"]) - left)
        used = model.new_bool_var(f"use_crane_{key}_{day}")
        model.add(used <= contracts[key])
        model.add(sum(minutes) <= shift * used)
        overtime = model.new_int_var(0, shift - regular, f"crane_ot_{key}_{day}")
        model.add(overtime >= sum(minutes) - regular * used)
        prices.extend((used * crane["daily"], sum(minutes) * crane["operating"],
                       overtime * crane["overtime"]))

    cuts = _daily_cuts(inst, days, integer, model, prices)
    receives, sends, route_arcs = _project_trips(inst, limit, days, integer, model, prices)
    _daily_stocks(inst, days, model, prices, cuts, releases, completions, receives, sends)
    if checkpoints:
        add_checkpoints(inst, checkpoints, days, limit, model, decisions, route_arcs, cohorts)
    cost = cp.LinearExpr.sum(prices)
    model.add(cost >= cost_floor)
    model.minimize(finish if objective == "makespan" else cost)
    return DailyModel(model, finish, cost, decisions, {"makespan": time_floor, "cost": cost_floor})


def terminal_weld_window(inst: Instance) -> int:
    """Return optimistic welding minutes before the latest factory load (R35)."""
    shortest_load = min((inst.routes[key]["load_min"] for key in ("FW", "FS")
                         if inst.routes[key]["trucks"]), default=0)
    shift = inst.labour["weld"]
    latest = min(shift["end_min"], inst.cutting["regular_end_min"] - shortest_load)
    return max(0, latest - shift["open_min"])


def project_schedule(inst: Instance, tables: Tables, finish: int) -> dict[tuple, int]:
    """Project a replayed schedule to the master decision keys for warm starts."""
    projection = Counter({("finish",): finish})
    modules = {module.id: module for module in inst.modules}
    membership = {(mod.id, op): key for key, members in _cohorts(inst).items()
                  for mod in members for op in (key[0],)}
    assembly = inst.labour["assembly"]
    cal = WorkCalendar(assembly["open_min"], assembly["end_min"])
    work = defaultdict(list)
    for row in tables["work"]:
        work[row["module"], row["operation"]].append(row)
    for (mid, op), rows in work.items():
        key = membership[mid, op]
        rows.sort(key=lambda row: row["day"])
        first, last = rows[0], rows[-1]
        start, end = first["start_min"], last["end_min"]
        projection["start", *key, first["day"]] += 1
        projection["end", *key, last["day"]] += 1
        if start and start % DAY == 0:
            projection["midnight_start", *key, first["day"]] += 1
        assigned = [(row["end_min"] - row["start_min"]) * row["crew"] for row in rows]
        if op == "assembly":
            group = key[1:3]
            lo, hi = ("level_start", *group), ("level_end", *group)
            projection[lo] = min(projection.get(lo, cal.elapsed(start)), cal.elapsed(start))
            projection[hi] = max(projection[hi], cal.elapsed(end))
            assigned[-1] -= sum(assigned) - inst.assembly_at(modules[mid])["effort"]
        for row, effort in zip(rows, assigned, strict=True):
            projection["effort", *key, row["day"]] += effort
    for row in tables["staff"]:
        op = row["operation"]
        projection["core", op] = row["core"]
        projection["temp", op, row["day"]] = row["temporary"]
    for row in tables["crane_contracts"]:
        projection["contract", row["crane"]] = row["contracted"]
    for row in tables["placements"]:
        key = membership[row["module"], "assembly"]
        projection["placement", row["crane"], *key, row["day"]] += 1
    for row in tables["cuts"]:
        projection["cut", row["plate"], row["day"]] += 1
    trip_keys = {}
    for row in tables["trips"]:
        key = row["route"], event_day(row["start_min"]), event_day(row["arrival_min"])
        projection["trips", *key] += 1
        trip_keys[row["trip"]] = key
    for row in tables["cargo"]:
        projection["cargo", *trip_keys[row["trip"]], row["type"]] += row["quantity"]
    return dict(projection)
