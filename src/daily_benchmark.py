"""Benchmark daily relaxation bounds and independently verified minute schedules."""

from __future__ import annotations

import csv
import hashlib
import os
import platform
import shutil
import sys
from dataclasses import asdict, dataclass, replace
from datetime import datetime
from math import floor, inf, isfinite, nextafter
from pathlib import Path
from threading import Lock
from time import perf_counter

import ortools
from ortools.sat.python import cp_model as cp

from .daily import build_daily, project_schedule
from .daily_reconstruction import build_reconstruction, build_seed_repair
from .instance import DAY, load_instance
from .model import BuiltModel, build_model
from .results import write_json, write_tables
from .schedule import extract, verify
from .warm_start import _hint_schedule, load_full_schedule


@dataclass(frozen=True)
class DailyBenchmark:
    """Workbook, scope, gap threshold and phase settings for a benchmark.

    Set exact_seconds to None for unrestricted minute search without a
    solver time limit, or to zero to skip that phase. Set planning_seconds
    to zero to go directly to minute search when the exact phase is enabled.
    """

    structure: Path
    production: Path
    logistics: Path
    objective: str
    policy: str = "sequential"
    seed_run: Path | None = None
    notebook: Path | None = None
    results: Path = Path("results")
    currency: str = "workbook currency"
    finish_limit: int | None = None
    horizon_days: int | None = None
    gap_target: float = 0.001
    planning_seconds: float = 60
    reconstruction_seconds: float = 60
    repair_seconds: float = 120
    certificate_seconds: float = 1200
    exact_seconds: float | None = 0
    repair_slack_days: int = 1
    daily_probing_level: int = 0
    daily_presolve_iterations: int = 1
    terminal_weld_bound: bool = True
    repair_daily_candidate: bool = False
    workers: int = 4
    random_seed: int = 0


def case_study_benchmark(objective: str, **overrides) -> DailyBenchmark:
    """Configure the 432-module case, selecting the verified objective-specific seed."""
    seeds = {
        "makespan": "2026-12-10_185445_483217_priority_packing/case_study",
        "cost": "2026-12-10_190038_863867_priority_packing/cost_8_9",
    }
    if objective not in seeds:
        raise ValueError(f"Unknown objective {objective!r}")
    defaults = dict(seed_run=Path("results") / seeds[objective], currency="Toman",
                    notebook=Path("notebooks/07_daily_benchmark.ipynb"))
    return DailyBenchmark(
        Path("data/raw/Structure-Data-v1.xlsx"),
        Path("data/parameters/production_assembly.xlsx"),
        Path("data/parameters/transport_storage.xlsx"), objective, **(defaults | overrides),
    )


def reviewed_case_study_benchmark(objective: str, **overrides) -> DailyBenchmark:
    """Use the revised workbooks and the replayed incumbent for each objective."""
    review = Path("data/parameters/review")
    results = Path("results")
    seeds = {
        "makespan": results / "2026-12-11_175406_661620_432_day36_seed_cost",
        "cost": results / "2026-12-11_185542_229252_daily_Structure-Data-v1_cost"
        / "plans/minute_seed_repair",
    }
    if objective not in seeds:
        raise ValueError(f"Unknown objective {objective!r}")
    defaults = dict(
        production=review / "production_assembly.xlsx",
        logistics=review / "transport_storage.xlsx",
        seed_run=seeds[objective],
        finish_limit=51_411 if objective == "makespan" else None,
        horizon_days=50 if objective == "cost" else None,
        planning_seconds=40, reconstruction_seconds=12, repair_seconds=15,
        certificate_seconds=0, repair_daily_candidate=True,
    )
    return replace(case_study_benchmark(objective), **(defaults | overrides))


def _integer_bound(value: float) -> int:
    """Round a floating CP-SAT bound conservatively beyond exact double integers."""
    return floor(nextafter(value, -inf) if abs(value) >= 2**53 else value)


def _peak_rss_bytes() -> int | None:
    """Read the process lifetime peak resident memory when exposed by the OS."""
    if sys.platform == "win32":
        try:
            import psutil
        except ImportError:
            return None
        return psutil.Process().memory_info().peak_wset
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def run_daily_benchmark(settings: DailyBenchmark, root: Path = Path(".")) -> Path:
    """Run planning, reconstruction and certification, saving scoped results.

    Only a verified minute schedule can change the upper bound. The daily
    relaxation and optional unrestricted minute search can change the lower
    bound. An objective cap comes only from a verified incumbent.
    """
    budgets = (settings.planning_seconds, settings.reconstruction_seconds,
               settings.repair_seconds, settings.certificate_seconds)
    if (settings.objective not in {"makespan", "cost"} or settings.policy not in
            {"sequential", "parallel"} or not all(isfinite(x) and x >= 0 for x in budgets)
            or (settings.exact_seconds is not None
                and (not isfinite(settings.exact_seconds) or settings.exact_seconds < 0))
            or (settings.planning_seconds == 0 and settings.exact_seconds == 0)
            or not 0 <= settings.gap_target < 1
            or settings.repair_slack_days < 0 or settings.workers < 1
            or settings.daily_probing_level < 0 or settings.daily_presolve_iterations < 1
            or not 0 <= settings.random_seed < 2**31):
        raise ValueError("Invalid daily benchmark settings")
    clock = perf_counter()
    now = datetime.now().astimezone()
    folder = root / settings.results / (
        f"{now:%Y-%m-%d_%H%M%S_%f}_daily_{settings.structure.stem}_{settings.objective}"
    )
    folder.mkdir(parents=True, exist_ok=False)
    for name in ("inputs", "logs", "plans"):
        (folder / name).mkdir()
    summary = dict(
        status="RUNNING", started_at=now.isoformat(), objective=settings.objective,
        settings={key: str(value) if isinstance(value, Path) else value
                  for key, value in asdict(settings).items()},
        environment=dict(python=sys.version, ortools=ortools.__version__,
                         platform=platform.platform(), cpu=platform.processor(),
                         logical_cpus=os.cpu_count(), starting_process_peak_rss_bytes=_peak_rss_bytes()),
        phases=[], inputs={},
    )
    write_json(folder / "summary.json", summary)
    try:
        with (folder / "logs/certificate.csv").open("w", newline="", encoding="utf-8") as log:
            _benchmark(settings, root, folder, summary, csv.writer(log), log.flush, clock)
    except KeyboardInterrupt:
        summary.update(status="INTERRUPTED", elapsed_seconds=perf_counter() - clock)
        write_json(folder / "summary.json", summary)
        raise
    except Exception as error:
        summary.update(status="FAILED", error=repr(error), elapsed_seconds=perf_counter() - clock)
        write_json(folder / "summary.json", summary)
        raise
    return folder


def _benchmark(settings: DailyBenchmark, root: Path, folder: Path, summary: dict,
               events, flush, clock: float) -> None:
    """Execute the two search scopes and keep a single verified gap timeline."""
    snapshots = {}
    for key in ("structure", "production", "logistics", "notebook"):
        relative = getattr(settings, key)
        if relative is None:
            continue
        source = root / relative
        target = folder / "inputs" / key / source.name
        target.parent.mkdir()
        shutil.copyfile(source, target)
        snapshots[key] = target
        summary["inputs"][key] = dict(source=str(source), snapshot=str(target.relative_to(folder)),
                                      sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    instance = load_instance(*(snapshots[key] for key in ("structure", "production", "logistics")),
                             settings.policy)
    workbook_days = instance.days
    if settings.horizon_days is not None:
        if settings.horizon_days < workbook_days:
            raise ValueError("Use a completion limit to search within the workbook horizon")
        instance = replace(instance, days=settings.horizon_days)
    write_json(folder / "inputs/normalized.json", asdict(instance) | {"currency": settings.currency})
    summary.update(modules=len(instance.modules), currency_quantum=instance.currency_quantum,
                   first_verified_seconds=None, first_new_verified_seconds=None,
                   first_improvement_seconds=None,
                   gap_certified_seconds=None, best_verified_schedule=None,
                   global_lower_bound=0, verified_upper_bound=None, global_relative_gap=None,
                   global_infeasibility_proved=False)
    if settings.finish_limit is not None and not 1 <= settings.finish_limit <= instance.horizon:
        raise ValueError("Completion deadline must fall within the planning horizon")
    lock = Lock()
    best_tables, best_values = None, None
    objective = settings.objective
    value_index = 0 if objective == "cost" else 1
    events.writerow(["elapsed_seconds", "phase", "event", "global_lb", "verified_ub", "gap"])

    def record(phase: str, event: str) -> None:
        """Publish the gap only when an independently verified upper bound exists."""
        elapsed, lb, ub = (perf_counter() - clock, summary["global_lower_bound"],
                           summary["verified_upper_bound"])
        if ub is not None and lb > ub:
            raise AssertionError(f"Global lower bound {lb} exceeds verified upper bound {ub}")
        gap = None if ub is None else (ub - lb) / max(1, abs(ub))
        summary["global_relative_gap"] = gap
        if (gap is not None and gap <= settings.gap_target
                and summary["gap_certified_seconds"] is None):
            summary["gap_certified_seconds"] = elapsed
        events.writerow([elapsed, phase, event, lb, ub, gap])
        flush()

    def bound(value: float | int, phase: str, solver: cp.CpSolver | None = None) -> None:
        """Accept a bound only from the global search scopes."""
        if not isfinite(value):
            return
        with lock:
            rounded = _integer_bound(value) if isinstance(value, float) else value
            if rounded > summary["global_lower_bound"]:
                summary["global_lower_bound"] = rounded
                record(phase, "bound")
            if solver is not None and summary["gap_certified_seconds"] is not None:
                solver.stop_search()

    def candidate(tables: dict, expected: tuple[int, int, int], phase: str) -> bool:
        """Replay the entire running project before accepting a minute witness."""
        nonlocal best_tables, best_values
        checked = verify(instance, tables, *expected)
        target = folder / "plans" / phase
        target.mkdir()
        write_json(target / "verification.json", checked)
        if not checked["passed"]:
            raise ValueError(f"{phase} schedule failed independent replay: {checked['errors'][:5]}")
        if settings.finish_limit is not None and expected[1] > settings.finish_limit:
            return False
        elapsed = perf_counter() - clock
        if summary["first_verified_seconds"] is None:
            summary["first_verified_seconds"] = elapsed
        if phase != "seed" and summary["first_new_verified_seconds"] is None:
            summary["first_new_verified_seconds"] = elapsed
        ub = expected[value_index]
        if (best_values is not None and ub < best_values[value_index]
                and summary["first_improvement_seconds"] is None):
            summary["first_improvement_seconds"] = elapsed
        if best_values is None or ub <= best_values[value_index]:
            write_tables(target / "tables", tables)
            write_json(target / "summary.json", checked)
            best_tables, best_values = tables, expected
            summary.update(verified_upper_bound=ub, best_verified_schedule=str(
                target.relative_to(folder)), total_cost_cu=expected[0], completion_min=expected[1],
                first_site_delivery_min=expected[2])
        record(phase, "verified_schedule")
        write_json(folder / "summary.json", summary)
        return True

    def deadline() -> int | None:
        """Use a verified finish cap only for makespan or an explicit deadline."""
        if objective == "makespan" and best_values is not None:
            return best_values[1]
        return settings.finish_limit

    def building(phase: str) -> None:
        """Publish the phase before model construction starts."""
        summary.update(active_phase=phase, active_stage="building")
        record(phase, "build_start")
        write_json(folder / "summary.json", summary)

    def solve_phase(
        model: cp.CpModel, phase: str, budget: float | None, build_s: float,
        global_scope: bool, live_model: BuiltModel | None = None,
    ) -> tuple[cp.CpSolver, cp.CpSolverStatus]:
        """Run a phase and persist its solver log, size and timing."""
        validation = model.validate()
        if validation:
            raise ValueError(f"{phase}: {validation}")
        solver = cp.CpSolver()
        solver.parameters.num_workers = settings.workers
        solver.parameters.random_seed = settings.random_seed
        if budget is not None:
            solver.parameters.max_time_in_seconds = budget
        solver.parameters.log_search_progress = True
        solver.parameters.log_to_stdout = False
        if phase.startswith("daily_"):
            solver.parameters.cp_model_probing_level = settings.daily_probing_level
            solver.parameters.max_presolve_iterations = settings.daily_presolve_iterations
        if phase == "minute_seed_repair":
            solver.parameters.cp_model_probing_level = 0
            solver.parameters.max_presolve_iterations = 1
        if global_scope:
            solver.best_bound_callback = lambda value: bound(value, phase, solver)
        callback = None
        if live_model is not None:
            class LiveIncumbents(cp.CpSolverSolutionCallback):
                """Replay and publish improvements during the unrestricted search."""

                def on_solution_callback(self) -> None:
                    """Stop once the global bound and verified schedule meet the target."""
                    values = tuple(self.value(expr) for expr in (
                        live_model.cost, live_model.finish, live_model.parts["first_delivery"],
                    ))
                    with lock:
                        if best_values is None or values[value_index] < best_values[value_index]:
                            label = f"{phase}_{values[value_index]}"
                            candidate(extract(instance, live_model, self), values, label)
                        if summary["gap_certified_seconds"] is not None:
                            self.stop_search()

            callback = LiveIncumbents()
        path = folder / "logs" / f"{phase}.log"
        budget_label = "no time limit" if budget is None else f"{budget:g} s"
        summary.update(active_phase=phase, active_stage="searching")
        record(phase, "search_start")
        write_json(folder / "summary.json", summary)
        print(f"{folder.name} | {phase} | {budget_label}, {settings.workers} workers", flush=True)
        with path.open("w", encoding="utf-8", buffering=1) as log:
            solver.log_callback = lambda line: log.write(line + "\n")
            status = solver.solve(model, callback)
        entry = dict(phase=phase, status=solver.status_name(status), build_seconds=build_s,
                     solver_seconds=solver.wall_time, budget_seconds=budget, global_scope=global_scope,
                     variables=len(model.proto.variables), constraints=len(model.proto.constraints),
                     process_peak_rss_bytes=_peak_rss_bytes())
        if global_scope and status in (cp.UNKNOWN, cp.FEASIBLE, cp.OPTIMAL):
            bound(solver.best_objective_bound, phase)
            entry["lower_bound"] = _integer_bound(solver.best_objective_bound)
        if status in (cp.OPTIMAL, cp.FEASIBLE):
            entry["selected_objective"] = solver.objective_value
        summary["phases"].append(entry)
        summary.pop("active_phase", None)
        summary.pop("active_stage", None)
        write_json(folder / "summary.json", summary)
        if status == cp.MODEL_INVALID or (global_scope and status == cp.INFEASIBLE
                                         and best_values is not None):
            raise RuntimeError(f"{phase}: {solver.status_name(status)} with benchmark data")
        if global_scope and status == cp.INFEASIBLE:
            summary["global_infeasibility_proved"] = True
        return solver, status

    def master(phase: str, budget: float, hint: dict | None) -> dict | None:
        """Solve the daily relaxation and archive its selected plan."""
        building(phase)
        start = perf_counter()
        daily = build_daily(instance, objective, deadline(),
                            terminal_weld_bound=settings.terminal_weld_bound)
        selected = daily.cost if objective == "cost" else daily.finish
        if summary["global_lower_bound"] > daily.floors[objective]:
            daily.model.add(selected >= summary["global_lower_bound"])
        if best_values is not None and objective == "cost":
            daily.model.add(daily.cost <= best_values[0])
        if hint is not None:
            for key, var in daily.decisions.items():
                value = hint.get(key, 0)
                limits = list(var.proto.domain)
                if limits[0] <= value <= limits[-1]:
                    daily.model.add_hint(var, value)
        bound(daily.floors[objective], "analytic")
        if summary["gap_certified_seconds"] is not None:
            summary.pop("active_phase", None)
            summary.pop("active_stage", None)
            return None
        solver, status = solve_phase(daily.model, phase, budget, perf_counter() - start, True)
        if status not in (cp.FEASIBLE, cp.OPTIMAL):
            return None
        plan = {key: solver.value(var) for key, var in daily.decisions.items()}
        write_json(folder / "plans" / f"{phase}.json", {
            "completion_min": solver.value(daily.finish), "relaxed_cost_cu": solver.value(daily.cost),
            "decisions": [{"key": key, "value": value} for key, value in plan.items() if value],
        })
        return plan

    def minute(phase: str, budget: float | None, plan: dict | None, *, strict: bool = False,
               seed_repair: bool = False) -> bool:
        """Solve a reconstruction candidate or the unrestricted minute fallback."""
        if (budget == 0 or summary["gap_certified_seconds"] is not None
                or summary["global_infeasibility_proved"]):
            return False
        building(phase)
        start = perf_counter()
        limit = deadline()
        if seed_repair:
            limit = min(limit or instance.horizon,
                        best_values[1] + settings.repair_slack_days * DAY)
            built = build_seed_repair(instance, objective, best_tables, limit,
                                      slack_days=settings.repair_slack_days)
        elif plan is None:
            built = build_model(instance, objective, finish_limit=limit)
            objective_key = "cost_cu" if objective == "cost" else "completion_min"
            bound(built.parts["objective_floors"][objective_key], "analytic")
            if summary["gap_certified_seconds"] is not None:
                summary.pop("active_phase", None)
                summary.pop("active_stage", None)
                return False
            if best_tables is not None:
                _hint_schedule(built, instance, best_tables)
        else:
            slack = 0 if strict else settings.repair_slack_days
            plan_limit = min(instance.horizon, ((plan["finish",] - 1) // DAY + 1 + slack) * DAY)
            limit = min(limit or instance.horizon, plan_limit)
            built = build_reconstruction(instance, objective, plan, finish_limit=limit,
                                         strict=strict, slack_days=slack)
            if plan is seed and best_tables is not None and best_values[1] <= limit:
                _hint_schedule(built, instance, best_tables)
        selected = built.cost if objective == "cost" else built.finish
        built.model.add(selected >= summary["global_lower_bound"])
        if best_values is not None:
            built.model.add(selected <= best_values[value_index])
        solver, status = solve_phase(built.model, phase, budget, perf_counter() - start,
                                    not seed_repair and plan is None,
                                    live_model=built if budget is None else None)
        if status in (cp.OPTIMAL, cp.FEASIBLE):
            values = tuple(solver.value(expr) for expr in
                           (built.cost, built.finish, built.parts["first_delivery"]))
            if (budget is None and best_values is not None
                    and values[value_index] >= best_values[value_index]):
                return True
            return candidate(extract(instance, built, solver), values, phase)
        return False

    if settings.seed_run is not None:
        tables, values = load_full_schedule(root / settings.seed_run)
        if instance.days > workbook_days:
            core = {row["operation"]: row["core"] for row in tables["staff"] if not row["day"]}
            present = {(row["operation"], row["day"]) for row in tables["staff"]}
            tables["staff"].extend(
                dict(operation=op, day=day, core=core[op], temporary=0)
                for op in core for day in range(workbook_days, instance.days)
                if (op, day) not in present
            )
        candidate(tables, values, "seed")
    if best_values is not None:
        minute("minute_seed_repair", settings.repair_seconds, None, seed_repair=True)
    initial = None
    if settings.planning_seconds:
        seed = (None if best_tables is None else
                project_schedule(instance, best_tables, best_values[1]))
        initial = master("daily_planning", settings.planning_seconds, seed)
        if initial is not None or seed is not None:
            plan = initial if initial is not None else seed
            strict_verified = minute("minute_strict", settings.reconstruction_seconds,
                                     plan, strict=True)
            if best_values is None or (settings.repair_daily_candidate and not strict_verified
                                       and initial is not None and initial != seed):
                minute("minute_repair", settings.repair_seconds, plan)
    if (settings.certificate_seconds and summary["gap_certified_seconds"] is None
            and not summary["global_infeasibility_proved"]):
        hint = (initial if best_tables is None
                else project_schedule(instance, best_tables, best_values[1]))
        final = master("daily_certificate", settings.certificate_seconds, hint)
        if final is not None and final != initial:
            minute("minute_final", settings.reconstruction_seconds, final, strict=True)
    minute("minute_unrestricted", settings.exact_seconds, None)
    status = ("PROVEN_INFEASIBLE" if summary["global_infeasibility_proved"] else
              "GAP_CERTIFIED" if summary["gap_certified_seconds"] is not None else
              "VERIFIED_GAP_OPEN" if best_values is not None else "NO_VERIFIED_SCHEDULE")
    summary.update(status=status, elapsed_seconds=perf_counter() - clock)
    write_json(folder / "summary.json", summary)
