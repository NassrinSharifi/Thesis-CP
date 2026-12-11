"""Two-module CP-SAT pilot for the day-based formulation.

The existing minute model is imported only for the reference and independent
schedule replay. Daily planning and window scheduling build their own models.
"""

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import platform
from zoneinfo import ZoneInfo

import ortools
from ortools.sat.python import cp_model as cp

from src.instance import DAY, Instance, Module
from src.model import build_model
from src.results import write_json
from src.schedule import Tables, extract, verify


@dataclass(frozen=True)
class Scenario:
    """Route fleet and authorized assembly overtime for the fixed example."""

    name: str
    trucks: int
    overtime_min: int


@dataclass(frozen=True)
class Candidate:
    """A daily first-start and last-finish bucket per assembly cohort."""

    starts: tuple[int, ...]
    finishes: tuple[int, ...]
    estimated_cost: int


MODULES = ("A", "B")
SECONDS, WORKERS, SEED = 5, 1, 0
FIXTURE = Path(__file__).resolve().parents[2] / "data/parameters/two_module_pilot.json"


def instance_for(scenario: Scenario, fixture: dict) -> Instance:
    """Apply the fleet and overtime scenario to the same normalized input."""
    inputs = fixture["instance"]
    assembly = inputs["labour"]["assembly"]
    labour = inputs["labour"] | {
        "assembly": assembly | {
            "end_min": assembly["regular_end_min"] + scenario.overtime_min,
        },
    }
    routes = inputs["routes"] | {"FS": inputs["routes"]["FS"] | {"trucks": scenario.trucks}}
    modules = [Module(**module) for module in inputs["modules"]]
    return Instance(**(inputs | dict(labour=labour, routes=routes, modules=modules)))


def _solver() -> cp.CpSolver:
    """Construct a reproducible, bounded CP-SAT solver."""
    solver = cp.CpSolver()
    solver.parameters.num_workers = WORKERS
    solver.parameters.random_seed = SEED
    solver.parameters.max_time_in_seconds = SECONDS
    return solver


def _stats(model: cp.CpModel, solver: cp.CpSolver, status: cp.CpSolverStatus) -> dict:
    """Return common model size and status diagnostics."""
    return dict(status=solver.status_name(status), variables=len(model.proto.variables),
                constraints=len(model.proto.constraints), solver_seconds=solver.wall_time)


def _fixed_cost(inst: Instance, paid_days: int) -> int:
    """Price commitments common to every schedule with the same finish day."""
    return (
        sum(data["regular"] for data in inst.labour.values()) * paid_days
        + len(MODULES) * inst.routes["FS"]["price"]
        + inst.lines["L1"]["daily"] + inst.cranes["C1"]["contract"]
        + sum(inst.assembly_at(module)["placement"] for module in inst.modules)
        * inst.cranes["C1"]["operating"]
    )


class _DailyProfiles(cp.CpSolverSolutionCallback):
    """Keep the lowest relaxed cost for each interface the windows consume."""

    def __init__(self, starts: list, finishes: list, cost: cp.LinearExpr) -> None:
        """Store the master expressions to project on each solution."""
        super().__init__()
        self.starts = starts
        self.finishes = finishes
        self.cost = cost
        self.profiles = {}

    def on_solution_callback(self) -> None:
        """Record each reachable start/finish profile once at its best cost."""
        starts = tuple(self.value(day) for day in self.starts)
        finishes = tuple(self.value(day) for day in self.finishes)
        key = starts, finishes
        cost = self.value(self.cost)
        self.profiles[key] = min(cost, self.profiles.get(key, cost))


def daily_plan(inst: Instance, deadline: int) -> tuple[list[Candidate], dict]:
    """Enumerate pilot daily profiles with an exact final day (R3--R9).

    Fabrication, staffing, route and day-one trip quantities are fixed input
    commitments in this experiment. Assembly effort can be split across days.
    Enumeration is used only for this two-module benchmark.
    """
    model = cp.CpModel()
    days = range(deadline)
    starts = [model.new_int_var(0, deadline - 1, f"{name}_first") for name in MODULES]
    finishes = [model.new_int_var(0, deadline - 1, f"{name}_last") for name in MODULES]
    model.add(finishes[0] <= starts[1])
    model.add(finishes[1] == deadline - 1)
    assembly = inst.labour["assembly"]
    regular = assembly["regular_end_min"] - assembly["open_min"]
    available = assembly["end_min"] - assembly["open_min"]
    charges = []
    work_by_day = [[] for _ in days]
    start_by_day = [[] for _ in days]
    placement_load = [[] for _ in days]
    for module, first, last in zip(inst.modules, starts, finishes):
        name = module.id
        recipe = inst.assembly_at(module)
        effort = []
        model.add(first <= last)
        for day in days:
            begin = model.new_bool_var(f"{name}_{day}_starts")
            end = model.new_bool_var(f"{name}_{day}_finishes")
            work = model.new_int_var(0, recipe["effort"], f"{name}_{day}_person_min")
            model.add(first == day).only_enforce_if(begin)
            model.add(first != day).only_enforce_if(~begin)
            model.add(last == day).only_enforce_if(end)
            model.add(last != day).only_enforce_if(~end)
            model.add(work >= recipe["placement"] * begin)
            model.add(work >= end)
            model.add(work == 0).only_enforce_if(~begin if day == 0 else ~end)
            work_by_day[day].append(work)
            start_by_day[day].append(begin)
            placement_load[day].append(recipe["placement"] * begin)
            effort.append(work)
        model.add(sum(effort) == recipe["effort"])
    route = inst.routes["FS"]
    cycle = sum(route[key] for key in ("load_min", "travel_min", "unload_min", "return_min"))
    model.add(len(MODULES) * cycle <= DAY * route["trucks"])
    crane = inst.cranes["C1"]
    for day, work in enumerate(work_by_day):
        model.add(sum(work) <= available)
        crane_active = model.new_bool_var(f"crane_active_{day}")
        model.add_max_equality(crane_active, start_by_day[day])
        model.add(sum(placement_load[day]) <= crane["end_min"] - crane["open_min"])
        overtime = model.new_int_var(0, available - regular, f"overtime_{day}")
        model.add_max_equality(overtime, [0, sum(work) - regular])
        charges.extend((inst.cranes["C1"]["daily"] * crane_active,
                        assembly["overtime"] * overtime))
    if deadline == 2:
        # Both modules unload on day one. Each day-two finish occupies site
        # space at midnight, whether its assembly began on day one or not.
        charges.extend(inst.module_volume[name] * inst.storage["S"]["holding"] * last
                       for name, last in zip(MODULES, finishes))
    cost = _fixed_cost(inst, deadline) + sum(charges)
    collector = _DailyProfiles(starts, finishes, cost)
    solver = _solver()
    solver.parameters.enumerate_all_solutions = True
    status = solver.solve(model, collector)
    if status != cp.OPTIMAL:
        raise RuntimeError(f"Daily profile enumeration ended {solver.status_name(status)}")
    profiles = [Candidate(first, last, value)
                for (first, last), value in collector.profiles.items()]
    profiles.sort(key=lambda plan: (plan.estimated_cost, plan.starts, plan.finishes))
    return profiles, _stats(model, solver, status)


def _fixed_tables(inst: Instance, weld: dict[str, list[int]]) -> Tables:
    """Create the known fabrication and resource records for physical replay."""
    cuts = []
    for slot in range(inst.plate_demand["P"]):
        start = inst.cutting["open_min"] + slot * inst.cutting["cut_min"]
        cuts.append(dict(line="L1", day=0, slot=slot, plate="P",
                         start_min=start, end_min=start + inst.cutting["cut_min"]))
    return dict(
        modules=[dict(module=m.id, type=m.type, slice=m.slice, level=m.level,
                      band=m.band, volume_vu=inst.module_volume[m.type])
                 for m in inst.modules],
        cuts=cuts,
        staff=[dict(operation=operation, day=day, core=1, temporary=0)
               for operation in inst.labour for day in range(inst.days)],
        crane_contracts=[dict(crane="C1", contracted=1)],
        work=[dict(module=name, operation="weld", day=0, start_min=start,
                   end_min=end, crew=1) for name, (start, end) in weld.items()],
        placements=[], trips=[], cargo=[],
    )


def minute_schedule(inst: Instance, weld: dict[str, list[int]], plan: Candidate) -> dict:
    """Schedule each day in CP-SAT and transfer its physical carry state."""
    tables = _fixed_tables(inst, weld)
    recipes = {module.id: inst.assembly_at(module) for module in inst.modules}
    remaining = {name: recipe["effort"] for name, recipe in recipes.items()}
    total_effort = sum(remaining.values())
    route = inst.routes["FS"]
    forward = route["load_min"] + route["travel_min"] + route["unload_min"]
    cycle = forward + route["return_min"]
    labour = inst.labour["assembly"]
    close = labour["regular_end_min"]
    crane = inst.cranes["C1"]
    site_stock: set[str] = set()
    placed: set[str] = set()
    blocks = []
    last_day = max(plan.finishes)
    for day in range(last_day + 1):
        offset = day * DAY
        model = cp.CpModel()
        deliveries, loads, trips = {}, {}, []
        assembly, placements, work, overtime, ends = [], [], {}, [], []
        if day == 0:
            for name in MODULES:
                load = model.new_int_var(weld[name][1], close - forward, f"{name}_load")
                loads[name] = load
                deliveries[name] = load + forward
                trips.append(model.new_fixed_size_interval_var(load, cycle, f"{name}_trip"))
            model.add_cumulative(trips, [1] * len(trips), inst.routes["FS"]["trucks"])

        for name, first, last in zip(MODULES, plan.starts, plan.finishes):
            if not first <= day <= last:
                continue
            if day and (name not in site_stock or (day > first and name not in placed)):
                model.add_bool_or([])
            limit = offset + labour["end_min"]
            start = model.new_int_var(offset + labour["open_min"], limit, f"{name}_start")
            end = model.new_int_var(offset + labour["open_min"] + 1, limit, f"{name}_end")
            placement = recipes[name]["placement"]
            lower = placement if day == first else 1
            upper = remaining[name] - int(day < last)
            duration = model.new_int_var(lower, max(lower, upper), f"{name}_work")
            model.add(duration <= upper)
            if day == last:
                model.add(duration == remaining[name])
            if day == 0:
                model.add(start >= deliveries[name])
            if day == first:
                model.add(start >= offset + crane["open_min"])
                model.add(start + placement <= offset + crane["end_min"])
                placements.append(model.new_fixed_size_interval_var(
                    start, placement, f"{name}_placement",
                ))
            assembly.append(model.new_interval_var(start, duration, end, name))
            work[name] = start, end, duration
            ends.append(end)
            after_start = model.new_int_var(0, limit - offset - close, f"{name}_start_ot")
            after_end = model.new_int_var(0, limit - offset - close, f"{name}_end_ot")
            model.add_max_equality(after_start, [0, start - offset - close])
            model.add_max_equality(after_end, [0, end - offset - close])
            overtime.append(after_end - after_start)
        if "B" in work:
            if "A" in work:
                model.add(work["A"][1] <= work["B"][0])
            elif remaining["A"]:
                model.add_bool_or([])
        if assembly:
            model.add_no_overlap(assembly)
        if placements:
            model.add_no_overlap(placements)

        # With fixed first/last days, locally prefer lower overtime, then more
        # completed work and earlier times. This is a window construction rule.
        elapsed = sum(end - offset for end in ends) + sum(loads.values())
        priority = DAY * (2 * len(MODULES) + 1)
        progress = sum(values[2] for values in work.values())
        model.minimize(priority * ((total_effort + 1) * sum(overtime)
                                   - progress) + elapsed)
        solver = _solver()
        status = solver.solve(model)
        blocks.append(_stats(model, solver, status) | dict(
            day=day + 1, incoming_remaining_min=remaining.copy(),
            incoming_site_modules=sorted(site_stock), incoming_placed_modules=sorted(placed),
        ))
        if status not in (cp.OPTIMAL, cp.FEASIBLE):
            return dict(status=solver.status_name(status), blocks=blocks)
        for name, load in loads.items():
            start = solver.value(load)
            arrival = start + forward
            tables["trips"].append(dict(
                trip=name, route="FS", start_min=start, load_end_min=start + route["load_min"],
                unload_start_min=arrival - route["unload_min"], arrival_min=arrival,
                return_end_min=arrival + route["return_min"],
            ))
            tables["cargo"].append(dict(trip=name, type=name, quantity=1,
                                       volume_vu=inst.module_volume[name]))
            site_stock.add(name)
        for name, (start, end, duration) in work.items():
            begin = solver.value(start)
            tables["work"].append(dict(module=name, operation="assembly", day=day,
                                       start_min=begin, end_min=solver.value(end), crew=1))
            if day == plan.starts[MODULES.index(name)]:
                placed.add(name)
                tables["placements"].append(dict(
                    crane="C1", module=name, day=day, start_min=begin,
                    end_min=begin + recipes[name]["placement"],
                ))
            remaining[name] -= solver.value(duration)
            if not remaining[name]:
                site_stock.remove(name)
                placed.remove(name)
        blocks[-1]["outgoing_remaining_min"] = remaining.copy()
        blocks[-1]["outgoing_site_modules"] = sorted(site_stock)
        blocks[-1]["outgoing_placed_modules"] = sorted(placed)
    assembly_rows = [row for row in tables["work"] if row["operation"] == "assembly"]
    completion = max(row["end_min"] for row in assembly_rows)
    first_delivery = min(row["arrival_min"] for row in tables["trips"])
    overtime_minutes = sum(
        max(0, row["end_min"] - max(row["start_min"], row["day"] * DAY + close))
        for row in assembly_rows
    )
    occupied_nights = sum(inst.module_volume[row["module"]] for row in assembly_rows
                          if row["day"] == 1)
    cost = (
        _fixed_cost(inst, last_day + 1)
        + len({row["day"] for row in tables["placements"]}) * inst.cranes["C1"]["daily"]
        + overtime_minutes * inst.labour["assembly"]["overtime"]
        + occupied_nights * inst.storage["S"]["holding"]
    )
    checked = verify(inst, tables, cost, completion, first_delivery)
    if not checked["passed"]:
        raise AssertionError(checked["errors"])
    return dict(status="VERIFIED", blocks=blocks, verification=checked, tables=tables,
                assembly_overtime_min=overtime_minutes, site_volume_nights=occupied_nights)


def full_minute(inst: Instance, weld: dict[str, list[int]], deadline: int) -> dict:
    """Solve the existing model with matching inputs and exact finish day."""
    weld_endpoints = {(name, "weld"): (start, start, end, end)
                      for name, (start, end) in weld.items()}
    built = build_model(inst, "cost", finish_limit=deadline * DAY,
                        endpoint_bands=weld_endpoints)
    built.model.add(built.finish > (deadline - 1) * DAY)
    for slot, cut in enumerate(built.parts["cutting_sequence"]):
        built.model.add(cut["start"] == inst.cutting["open_min"] + slot * inst.cutting["cut_min"])
    for trip in built.parts["trips"].values():
        built.model.add(
            trip["arrival"] <= inst.labour["assembly"]["regular_end_min"]
        ).only_enforce_if(trip["active"])
    solver = _solver()
    status = solver.solve(built.model)
    result = _stats(built.model, solver, status)
    if status != cp.OPTIMAL:
        return result
    best_cost = solver.value(built.cost)
    result["cost_bound"] = solver.best_objective_bound
    built.model.add(built.cost == best_cost)
    built.model.minimize(built.finish)
    status = solver.solve(built.model)
    if status != cp.OPTIMAL:
        raise RuntimeError(f"Reference cost tie-break ended {solver.status_name(status)}")
    tables = extract(inst, built, solver)
    checked = verify(inst, tables, best_cost, solver.value(built.finish),
                     solver.value(built.parts["first_delivery"]))
    if not checked["passed"]:
        raise AssertionError(checked["errors"])
    return result | dict(tiebreak_seconds=solver.wall_time, verification=checked, tables=tables)


def _metrics(run: dict) -> tuple[int, int]:
    """Return verified cost and completion minute for comparison."""
    checked = run["verification"]
    return checked["total_cost_cu"], checked["completion_min"]


def run_pilot(results: Path = Path("results"), input_path: Path = FIXTURE) -> Path:
    """Run the six scenario/deadline comparisons and save an audit trail."""
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = results / f"{stamp}_two_module_day_planning"
    folder.mkdir(parents=True, exist_ok=False)
    summary = dict(ortools=ortools.__version__, python=platform.python_version(),
                   platform=platform.platform(), workers=WORKERS, seed=SEED,
                   time_limit_seconds=SECONDS, comparisons=[])
    fixture = json.loads(input_path.read_text(encoding="utf-8"))
    weld = fixture["weld_intervals"]
    write_json(folder / "example.json", fixture)
    scenarios = [Scenario(**row) for row in fixture["scenarios"]]
    for scenario in scenarios:
        inst = instance_for(scenario, fixture)
        scenario_folder = folder / scenario.name
        scenario_folder.mkdir()
        write_json(scenario_folder / "inputs.json", asdict(inst))
        for deadline in (1, 2):
            plans, daily_stats = daily_plan(inst, deadline)
            checks = [minute_schedule(inst, weld, plan) for plan in plans]
            reference = full_minute(inst, weld, deadline)
            verified = [check for check in checks if check["status"] == "VERIFIED"]
            best = min(verified, key=_metrics) if verified else None
            full = reference.pop("tables", None)
            schedules = {"full_minute": full, "daily_plus_windows": None}
            for check in checks:
                timetable = check.pop("tables", None)
                if check is best:
                    schedules["daily_plus_windows"] = timetable
            bound = plans[0].estimated_cost
            if best is not None:
                if full is None or _metrics(best) != _metrics(reference):
                    raise AssertionError(f"Reference mismatch for {scenario.name}, day {deadline}")
                if bound > _metrics(best)[0]:
                    raise AssertionError("Relaxed cost is above verified cost")
                write_json(scenario_folder / f"day_{deadline}_schedules.json", schedules)
            elif reference["status"] != "INFEASIBLE" or any(
                check["status"] != "INFEASIBLE" for check in checks
            ):
                raise AssertionError(f"Inconclusive comparison for {scenario.name}, day {deadline}")
            entry = dict(
                scenario=scenario.name, exact_finish_day=deadline,
                relaxed_cost=bound, daily=daily_stats, reference=reference,
                window_cost=best["verification"]["total_cost_cu"] if best else None,
                window_finish_min=best["verification"]["completion_min"] if best else None,
                best_window_candidate=next((i for i, check in enumerate(checks)
                                            if check is best), None),
                candidates=[dict(plan=asdict(plan), **check)
                            for plan, check in zip(plans, checks)],
            )
            summary["comparisons"].append(entry)
    write_json(folder / "summary.json", summary)
    return folder
