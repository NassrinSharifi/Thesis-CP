"""
Solve protocol: warm start, anchors, the front walk, and saving of results.

Corresponds to "Solution Protocol" in formulation/CP-formulation.tex (rev. 3).
"""

from __future__ import annotations

import csv
import json
import os
import platform
import re
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

import ortools
from ortools.sat.python import cp_model as cp

from cp_bounds import block_chain, cost_lower_bound
from cp_instance import MICRO, CPInstance
from cp_plots import save_all_plots
from cp_schedule import Evaluation, evaluate_schedule
from cp_warmstart import greedy_schedule
from gridshell_cp import GridshellCP

STATUS_NAMES = {
    cp.OPTIMAL: "OPTIMAL",
    cp.FEASIBLE: "FEASIBLE",
    cp.INFEASIBLE: "INFEASIBLE",
    cp.MODEL_INVALID: "MODEL_INVALID",
    cp.UNKNOWN: "UNKNOWN",
}
"""Mapped by hand: CpSolver.status_name() raises TypeError in 9.15."""

SEARCH_START = re.compile(r"Starting search at ([0-9.]+)s")


@dataclass(frozen=True)
class SolveSettings:
    """
    Solver limits for each kind of solve.

    ``num_workers`` is always explicit (CLAUDE.md). ``f1_gap`` is the relative
    gap at which a cost solve stops; ``f2_gap`` is for makespan solves.
    """

    num_workers: int
    time_f2_s: float
    time_f1_s: float
    time_polish_s: float
    f1_gap: float = 0.001
    f2_gap: float = 0.0
    max_front_points: int = 40
    total_time_s: float | None = None
    random_seed: int = 42
    log_search: bool = False


@dataclass
class SolveOutcome:
    """Result of one solve; ``events`` is None when no schedule was found."""

    label: str
    objective: str
    status: str
    value: int | None
    bound: float | None
    build_s: float
    presolve_s: float | None
    solve_s: float
    first_solution_s: float | None
    best_solution_s: float | None
    events: dict | None = None
    values: dict[str, int] | None = None
    history: list[tuple[float, float]] = field(default_factory=list)
    log: list[str] = field(default_factory=list)


@dataclass
class FrontPoint:
    """One point of the front, evaluated independently of the solver."""

    name: str
    f1: float
    f2: int
    f1_status: str
    f2_status: str
    f1_bound: float | None
    certified: bool
    evaluation: Evaluation
    events: dict


class _Recorder(cp.CpSolverSolutionCallback):
    """Store the time and objective of every incumbent (plan item F5)."""

    def __init__(self) -> None:
        super().__init__()
        self.history: list[tuple[float, float]] = []

    def on_solution_callback(self) -> None:
        """Record the incumbent."""
        self.history.append((self.wall_time, self.objective_value))


def solve_once(
    inst: CPInstance,
    objective: str,
    settings: SolveSettings,
    time_limit: float,
    label: str,
    gap: float = 0.0,
    f1_ub: int | None = None,
    f2_ub: int | None = None,
    hint: dict[str, int] | None = None,
    fixed: dict | None = None,
) -> SolveOutcome:
    """
    Build the model and minimise one objective under optional bounds.

    With a makespan bound ``f2_ub`` the horizon is set to it, which is exact
    because the makespan is the last day of the schedule.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    objective : {"F1", "F2"}
        Objective to minimise.
    settings : SolveSettings
        Worker count, seed and logging.
    time_limit : float
        Wall-clock limit in seconds.
    label : str
        Name stored with the outcome.
    gap : float, optional
        Relative gap limit; 0 demands a proof.
    f1_ub, f2_ub : int or None, optional
        Epsilon-constraint bounds (micro-units, days).
    hint : dict or None, optional
        Variable values of a previous solution, by name.
    fixed : dict or None, optional
        If given, every event day is fixed to these events.

    Returns
    -------
    SolveOutcome
        Status, objective, bound, events, values and log.
    """
    start = time.perf_counter()
    horizon = min(f2_ub, inst.params.T_max) if f2_ub is not None else None
    built = GridshellCP(inst, horizon=horizon)
    if fixed is not None:
        built.fix_events(fixed)
    built.add_bound(f1_ub=f1_ub, f2_ub=f2_ub)
    built.minimize(objective)
    if hint is not None:
        built.add_hint(hint)
    build_s = time.perf_counter() - start

    solver = cp.CpSolver()
    prm = solver.parameters
    prm.max_time_in_seconds = time_limit
    prm.num_workers = settings.num_workers
    prm.random_seed = settings.random_seed
    prm.relative_gap_limit = gap
    prm.log_search_progress = True
    prm.log_to_stdout = settings.log_search
    log: list[str] = []
    solver.log_callback = log.append
    recorder = _Recorder()
    status = solver.solve(built.model, recorder)
    name = STATUS_NAMES[status]
    presolve = next(
        (float(m.group(1)) for m in map(SEARCH_START.search, log) if m), None
    )
    history = recorder.history
    outcome = SolveOutcome(
        label=label, objective=objective, status=name, value=None, bound=None,
        build_s=build_s, presolve_s=presolve, solve_s=solver.wall_time,
        first_solution_s=history[0][0] if history else None,
        best_solution_s=history[-1][0] if history else None,
        history=history, log=log,
    )
    if status in (cp.OPTIMAL, cp.FEASIBLE):
        outcome.value = round(solver.objective_value)
        outcome.bound = solver.best_objective_bound
        outcome.events = built.events(solver)
        outcome.values = built.values(solver)
    shown = _display(objective, outcome.value)
    print(f"  [{label}] {name} {shown} in {solver.wall_time:.1f} s", flush=True)
    return outcome


def _display(objective: str, value: float | None) -> str:
    """Format an objective value in display units."""
    if value is None:
        return ""
    return f"{value / MICRO:,.2f}" if objective == "F1" else f"{value} days"


def run_front(
    inst: CPInstance,
    settings: SolveSettings,
    results_root: str | Path,
    descriptor: str = "",
) -> Path:
    """
    Run the full protocol and write all outputs to a new dated folder.

    Steps: constructive schedule, completed by a fixed-event solve; min F2;
    min F1 at min F2; min F1; min F2 at min F1; epsilon walk in steps of one
    day; non-dominance filter.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    settings : SolveSettings
        Solver settings.
    results_root : str or Path
        Parent folder of the run folder.
    descriptor : str, optional
        Text added to the folder name.

    Returns
    -------
    Path
        The run folder.
    """
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    suffix = f"_{descriptor}" if descriptor else ""
    run_dir = Path(results_root) / f"{stamp}_{inst.name}{suffix}"
    run_dir.mkdir(parents=True, exist_ok=False)
    clock = time.perf_counter()
    outcomes: list[SolveOutcome] = []
    points: list[FrontPoint] = []

    def solve(*args, **kwargs) -> SolveOutcome:
        outcome = solve_once(inst, *args, **kwargs)
        outcomes.append(outcome)
        _save(inst, settings, run_dir, outcomes, points, clock, construct_s)
        return outcome

    def out_of_time() -> bool:
        limit = settings.total_time_s
        return limit is not None and time.perf_counter() - clock > limit

    construct_start = time.perf_counter()
    by_cost = greedy_schedule(inst, prefer="cost")
    by_makespan = greedy_schedule(inst, prefer="makespan")
    construct_s = time.perf_counter() - construct_start
    hint = fast_hint = None
    if by_cost is None:
        print("  Constructive schedule violates a constraint; none used.")
    else:
        hint = solve(
            "F1", settings, settings.time_polish_s, "complete_warm_start",
            fixed=by_cost[0],
        ).values
        fast_hint = hint
        if by_makespan[1].makespan < by_cost[1].makespan:
            fast_hint = solve(
                "F1", settings, settings.time_polish_s,
                "complete_warm_start_makespan", fixed=by_makespan[0],
            ).values

    fastest = solve("F2", settings, settings.time_f2_s, "min_F2",
                    gap=settings.f2_gap, hint=fast_hint)
    if fastest.events is None:
        _save(inst, settings, run_dir, outcomes, points, clock, construct_s)
        print(f"No schedule found ({fastest.status}). Saved to {run_dir}")
        return run_dir
    f2_floor = fastest.value
    seed = fastest.values
    if (by_makespan is not None and by_makespan[1].makespan <= f2_floor
            and fast_hint is not None
            and by_makespan[1].f1_micro < _f1(inst, fastest)):
        seed = fast_hint  # cheaper known schedule at this makespan
    fast_cost = solve("F1", settings, settings.time_f1_s, "min_F1_at_min_F2",
                      gap=settings.f1_gap, f2_ub=f2_floor, hint=seed)
    best_fast = fast_cost if fast_cost.events is not None else fastest

    start_hint = hint if hint is not None else best_fast.values
    cheapest = solve("F1", settings, settings.time_f1_s, "min_F1",
                     gap=settings.f1_gap, hint=start_hint)
    if cheapest.events is not None and _f1(inst, cheapest) > _f1(inst, best_fast):
        cheapest = solve("F1", settings, settings.time_f1_s, "min_F1_rehint",
                         gap=settings.f1_gap, hint=best_fast.values)
    if cheapest.events is not None:
        tight = solve("F2", settings, settings.time_polish_s, "min_F2_at_min_F1",
                      gap=settings.f2_gap, f1_ub=cheapest.value,
                      hint=cheapest.values)
        end = tight if tight.events is not None else cheapest
        points.append(_point(inst, "min_cost", cheapest, end))
        previous = end
        index = 0
        epsilon = points[-1].f2 - 1
        while (epsilon >= f2_floor and len(points) + 1 < settings.max_front_points
               and not out_of_time()):
            index += 1
            walk = solve("F1", settings, settings.time_f1_s, f"walk_{index}_F1",
                         gap=settings.f1_gap, f2_ub=epsilon, hint=previous.values)
            if walk.events is None:
                break
            finish = solve("F2", settings, settings.time_polish_s,
                           f"walk_{index}_F2", gap=settings.f2_gap,
                           f1_ub=walk.value, f2_ub=epsilon, hint=walk.values)
            end = finish if finish.events is not None else walk
            points.append(_point(inst, f"front_{index}", walk, end))
            previous = end
            epsilon = points[-1].f2 - 1
    fast_point = _point(inst, "min_makespan", best_fast, best_fast)
    fast_point.f2_status = fastest.status
    fast_point.certified = (
        fastest.status == "OPTIMAL" and fast_cost.status == "OPTIMAL"
        and settings.f1_gap == 0.0
    )
    points.append(fast_point)
    points[:] = _non_dominated(points)
    _save(inst, settings, run_dir, outcomes, points, clock, construct_s)
    print(f"Finished: {len(points)} points. Saved to {run_dir}")
    return run_dir


def _f1(inst: CPInstance, outcome: SolveOutcome) -> int:
    """Independently evaluated cost of an outcome, in micro-units."""
    return evaluate_schedule(inst, outcome.events).f1_micro


def _point(inst, name, f1_outcome: SolveOutcome, last: SolveOutcome) -> FrontPoint:
    """Evaluate a solution independently and build a front point."""
    ev = evaluate_schedule(inst, last.events)
    bound = None if f1_outcome.bound is None else f1_outcome.bound / MICRO
    certified = (f1_outcome.status == "OPTIMAL" and last.status == "OPTIMAL"
                 and last is not f1_outcome)
    return FrontPoint(name, ev.f1, ev.makespan, f1_outcome.status, last.status,
                      bound, certified, ev, last.events)


def _non_dominated(points: list[FrontPoint]) -> list[FrontPoint]:
    """Drop points dominated in (F1, F2) and exact duplicates (plan item C6)."""
    keep: list[FrontPoint] = []
    for p in sorted(points, key=lambda q: (q.f2, q.f1)):
        if any(q.f1 <= p.f1 and q.f2 <= p.f2 for q in keep):
            continue
        keep.append(p)
    return keep


def machine_info() -> dict:
    """
    Describe the machine: CPU model name, cores, RAM, operating system.

    ``platform.platform()`` reports Windows 11 as "Windows-10-10.0.22xxx", and
    ``platform.processor()`` returns the CPUID family string, not the model
    name, so both are read more carefully here.
    """
    info = {
        "host": platform.node(),
        "python": platform.python_version(),
        "ortools": ortools.__version__,
        "logical_cores": os.cpu_count(),
    }
    cpu = platform.processor()
    system = platform.platform()
    if platform.system() == "Windows":
        try:
            import winreg

            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
            )
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
        release, build = platform.release(), platform.version().split(".")[-1]
        if build.isdigit() and int(build) >= 22000:
            release = "11"
        system = f"Windows {release} (build {platform.version()})"
    info["processor"] = cpu
    info["system"] = system
    try:
        import psutil

        info["physical_cores"] = psutil.cpu_count(logical=False)
        info["ram_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except ImportError:
        pass
    return info


def _save(inst, settings, run_dir: Path, outcomes, points, clock, construct_s):
    """Write summary, front, timings, solver log, schedules and plots."""
    chain = block_chain(inst, inst.params.T_max)
    lb = cost_lower_bound(inst, chain)
    summary = {
        "instance": inst.name,
        "model": "CP-formulation.tex revision 3",
        "parameters": asdict(inst.params),
        "settings": asdict(settings),
        "machine": machine_info(),
        "analytic_bounds": {
            "makespan_days": chain.makespan_lb,
            "cost": {k: v / MICRO for k, v in lb.items()},
        },
        "run_timing": {
            "load_instance_s": round(inst.load_seconds, 3),
            "warm_start_construction_s": round(construct_s, 3),
            "total_run_s": round(time.perf_counter() - clock, 3),
        },
        "solves": [
            {
                "label": o.label, "objective": o.objective, "status": o.status,
                "value": o.value, "bound": o.bound,
                "build_s": round(o.build_s, 2),
                "presolve_s": o.presolve_s, "solve_s": round(o.solve_s, 2),
                "first_solution_s": o.first_solution_s,
                "best_solution_s": o.best_solution_s,
            }
            for o in outcomes
        ],
        "points": [
            {
                "name": p.name, "cost": p.f1, "makespan_days": p.f2,
                "cost_lower_bound": p.f1_bound, "certified": p.certified,
                "f1_status": p.f1_status, "f2_status": p.f2_status,
                "site_span": p.evaluation.site_span,
                "batches": p.evaluation.n_batches, "costs": p.evaluation.costs,
                "violations": p.evaluation.violations,
            }
            for p in points
        ],
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2),
                                          encoding="utf-8")
    with (run_dir / "timings.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "objective", "status", "value", "bound", "build_s",
                    "presolve_s", "solve_s", "first_solution_s", "best_solution_s"])
        for o in outcomes:
            w.writerow([o.label, o.objective, o.status, o.value, o.bound,
                        o.build_s, o.presolve_s, o.solve_s, o.first_solution_s,
                        o.best_solution_s])
    with (run_dir / "incumbents.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "wall_s", "objective"])
        for o in outcomes:
            w.writerows([o.label, t, v] for t, v in o.history)
    with (run_dir / "solver_log.txt").open("w", encoding="utf-8") as fh:
        for o in outcomes:
            fh.write(f"\n===== {o.label} =====\n")
            fh.write("\n".join(o.log))
    with (run_dir / "front.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["point", "cost", "makespan_days", "cost_lower_bound",
                    "certified", "violations"])
        for p in points:
            w.writerow([p.name, p.f1, p.f2, p.f1_bound, p.certified,
                        len(p.evaluation.violations)])
    for o in outcomes:
        if o.events is not None:
            _write_schedule(inst, o.label, o.events, run_dir)
    if points:
        save_all_plots(inst, points, run_dir / "plots")


def _write_schedule(inst: CPInstance, label: str, events: dict, run_dir: Path):
    """Write one solution's module events, plate batches and daily profiles."""
    folder = run_dir / "schedules"
    folder.mkdir(exist_ok=True)
    ev = evaluate_schedule(inst, events)
    with (folder / f"{label}_modules.csv").open("w", newline="",
                                                encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["module_type", "slice", "level", "welded", "dispatch_A",
                    "dispatch_B", "assembled"])
        for u, (m, k) in enumerate(inst.units):
            w.writerow([inst.module_ids[m], k, inst.unit_level[u],
                        events["d_f"][u], events["d_a"][u], events["d_b"][u],
                        events["d_s"][u]])
    with (folder / f"{label}_batches.csv").open("w", newline="",
                                                encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["plate_group", "cut_day", "plates"])
        for g, row in enumerate(events["gamma"]):
            for day in sorted(set(row)):
                w.writerow([inst.group_ids[g], day, row.count(day)])
    columns = {
        "day": ev.days, "plates_cut": ev.plates_cut, "batches": ev.batches,
        "lines": ev.lines, "line_startups": ev.startups,
        "modules_welded": ev.modules_welded, "welders": ev.welders,
        "volume_A_m3": ev.volume_a, "trucks_A": ev.trucks_a,
        "volume_B_m3": ev.volume_b, "trucks_B": ev.trucks_b,
        "modules_assembled": ev.modules_assembled, "crew": ev.crew,
        "factory_store_m3": ev.level_factory, "warehouse_m3": ev.level_warehouse,
        "site_store_m3": ev.level_site,
    }
    with (folder / f"{label}_daily.csv").open("w", newline="",
                                              encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(columns)
        w.writerows(zip(*columns.values()))
