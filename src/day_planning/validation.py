"""Reproduce the 28-module checks and bounded 432-module smoke test."""

from dataclasses import asdict, replace
from datetime import datetime
from math import floor
from pathlib import Path
from shutil import copy2
from time import perf_counter
from zoneinfo import ZoneInfo

import ortools
from ortools.sat.python import cp_model as cp

from src.daily import build_daily, project_schedule
from src.daily_benchmark import _peak_rss_bytes, case_study_benchmark
from src.daily_reconstruction import build_reconstruction, build_seed_repair
from src.instance import DAY, Instance, load_instance
from src.model import BuiltModel, build_model
from src.results import write_json
from src.schedule import extract, verify
from src.warm_start import _hint_schedule, load_full_schedule

from .assembly_windows import retime_assembly_windows


ROOT_28 = Path(
    "results/M14_diagnosis/day_one/2026-12-10_182913_858131_"
    "dummy_scale_M14_P20_L5_makespan/inputs"
)
FAST_28 = Path("results/2026-12-10_184942_190446_M14_day_one_priority/full_model_seed")
COST_28 = Path("results/2026-12-10_185945_118256_dummy_scale_M14_P20_L5_cost")


def _solve(
    model: cp.CpModel, seconds: float, workers: int, *, daily_presolve: bool = False,
) -> tuple[cp.CpSolver, dict]:
    """Solve with a fixed seed and save comparable pre-presolve diagnostics."""
    solver = cp.CpSolver()
    solver.parameters.num_workers = workers
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = seconds
    if daily_presolve:
        solver.parameters.cp_model_probing_level = 0
        solver.parameters.max_presolve_iterations = 1
    clock = perf_counter()
    first_solution = None

    def found() -> None:
        nonlocal first_solution
        if first_solution is None:
            first_solution = perf_counter() - clock

    # CP-SAT callbacks record solver incumbents. Replay is a separate step.
    callback = _FirstIncumbent(found)
    status = solver.solve(model, callback)
    record = dict(status=solver.status_name(status), budget_s=seconds,
                  variables=len(model.proto.variables), constraints=len(model.proto.constraints),
                  solver_s=solver.wall_time, first_solver_incumbent_s=first_solution,
                  process_peak_rss_bytes=_peak_rss_bytes())
    if status in (cp.UNKNOWN, cp.FEASIBLE, cp.OPTIMAL):
        record["bound"] = floor(solver.best_objective_bound)
    return solver, record


class _FirstIncumbent(cp.CpSolverSolutionCallback):
    """Record the time of the first solver incumbent in a phase."""

    def __init__(self, record) -> None:
        """Store the recorder called for each new incumbent."""
        super().__init__()
        self.record = record

    def on_solution_callback(self) -> None:
        """Notify the timing recorder."""
        self.record()


def _replay(inst: Instance, tables, values: tuple[int, int, int]) -> dict:
    """Validate a complete witness and add its project completion day."""
    checked = verify(inst, tables, *values)
    if not checked["passed"]:
        raise ValueError(checked["errors"])
    return checked | dict(completion_day=(values[1] + DAY - 1) // DAY)


def _run_minute(
    inst: Instance, built: BuiltModel, seconds: float, workers: int,
) -> tuple[dict, tuple | None]:
    """Return a solve record and only independently verified schedules."""
    solver, record = _solve(built.model, seconds, workers)
    if record["status"] not in {"OPTIMAL", "FEASIBLE"}:
        return record, None
    tables = extract(inst, built, solver)
    values = tuple(solver.value(value) for value in (
        built.cost, built.finish, built.parts["first_delivery"],
    ))
    clock = perf_counter()
    record["schedule"] = _replay(inst, tables, values)
    record["final_schedule_replay_s"] = perf_counter() - clock
    return record, (tables, values)


def run_checkpoint_validation(root: Path = Path("."), *, workers: int = 4) -> Path:
    """Compare cold 28-module daily plans with and without R30–R34."""
    source = [next((root / ROOT_28 / name).glob("*.xlsx"))
              for name in ("structure", "production", "logistics")]
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_28_module_checkpoints"
    input_folder = folder / "inputs"
    input_folder.mkdir(parents=True)
    paths = [Path(copy2(path, input_folder / path.name)) for path in source]
    standard = load_instance(*paths, "sequential")
    labour = standard.labour | {"assembly": standard.labour["assembly"] | {
        "core_limit": 4, "temp_limit": 0,
    }}
    stress = replace(standard, days=2, labour=labour)
    checkpoints = (720, 900)
    summary = dict(
        ortools=ortools.__version__, workers=workers, seed=0, checkpoint_minutes=checkpoints,
        source_inputs=[str(path.relative_to(root)) for path in source], cases={},
    )
    for case, inst in (("standard", standard), ("four_assemblers", stress)):
        for objective, budget in (("makespan", 8), ("cost", 12)):
            scenarios = summary["cases"][f"{case}_{objective}"] = {}
            for variant, minutes in (("daily", ()), ("checkpoints", checkpoints)):
                target = folder / case / objective / variant
                target.mkdir(parents=True)
                created = build_daily(inst, objective, checkpoints=minutes)
                if objective == "makespan":
                    day = created.model.new_int_var(0, inst.days - 1, "finish_day_index")
                    created.model.add_division_equality(day, created.finish - 1, DAY)
                    created.model.minimize(day)
                solver, master = _solve(created.model, budget, workers)
                result = scenarios[variant] = {"daily": master}
                if master["status"] in {"FEASIBLE", "OPTIMAL"}:
                    plan = {key: solver.value(var) for key, var in created.decisions.items()}
                    master.update(candidate_min=solver.value(created.finish),
                                  candidate_cost_cu=solver.value(created.cost))
                    write_json(target / "daily_plan.json", [
                        [key, value] for key, value in plan.items() if value
                    ])
                    for strict in (True, False):
                        phase = "strict" if strict else "repair"
                        built = build_reconstruction(inst, objective, plan, strict=strict,
                                                     slack_days=0 if strict else 1)
                        record, solved = _run_minute(inst, built, 12, workers)
                        result[phase] = record
                        if solved:
                            write_json(target / "schedule.json", solved[0])
                            break
                write_json(folder / "summary.json", summary)
    return folder


def _master(
    inst: Instance, deadline: int, workers: int, large: bool = False, hint: dict | None = None,
) -> dict:
    """Solve daily completion and deadline cost with separate objectives."""
    def build(objective: str):
        created = build_daily(inst, objective, deadline)
        if hint is not None:
            for key, var in created.decisions.items():
                value = hint.get(key, 0)
                if var.proto.domain[0] <= value <= var.proto.domain[-1]:
                    created.model.add_hint(var, value)
        return created

    built = build("makespan")
    days = built.model.new_int_var(0, inst.days - 1, "completion_day_index")
    built.model.add_division_equality(days, built.finish - 1, DAY)
    built.model.minimize(days)
    solver, day = _solve(built.model, 20 if large else 8, workers,
                         daily_presolve=hint is not None)
    day["analytic_day_lower_bound"] = (built.floors["makespan"] + DAY - 1) // DAY
    bound = day.pop("bound", None)
    day["day_lower_bound"] = max(day["analytic_day_lower_bound"], (bound or 0) + 1)
    if day["status"] in {"OPTIMAL", "FEASIBLE"}:
        day["candidate_day"] = solver.value(days) + 1

    built = build("cost")
    solver, cost = _solve(built.model, 20 if large else 12, workers,
                          daily_presolve=hint is not None)
    cost["analytic_bound"] = built.floors["cost"]
    if cost["status"] in {"UNKNOWN", "OPTIMAL", "FEASIBLE"}:
        cost["bound"] = max(cost["bound"], cost["analytic_bound"])
    plan = None
    if cost["status"] in {"OPTIMAL", "FEASIBLE"}:
        plan = {key: solver.value(var) for key, var in built.decisions.items()}
        cost["candidate_cost"] = solver.value(built.cost)
        cost["candidate_day"] = (solver.value(built.finish) + DAY - 1) // DAY
    return dict(day=day, cost=cost, plan=plan)


def _case(
    inst: Instance,
    seeds: list[tuple],
    *,
    workers: int,
    compare_full: bool,
    stress: bool = False,
) -> tuple[dict, dict]:
    """Compare cold daily choices, a warmed reference and day-window retiming."""
    deadline = inst.horizon
    phases = {}
    master = _master(inst, deadline, workers, large=not compare_full)
    plan = master.pop("plan")
    phases["daily_master"] = master
    schedules = {}
    if plan is not None:
        strict = build_reconstruction(inst, "cost", plan, finish_limit=deadline)
        phases["strict_daily_reconstruction"], solved = _run_minute(
            inst, strict, 12, workers,
        )
        if solved:
            seeds.append(solved)
            schedules["strict_daily_reconstruction"] = solved[0]
    if stress:
        old_tables, _ = seeds.pop(0)
        repair = build_seed_repair(inst, "cost", old_tables, deadline, slack_days=1)
        phases["stress_seed_construction"], solved = _run_minute(inst, repair, 25, workers)
        if solved:
            seeds.append(solved)
    if not seeds:
        return phases, schedules
    for tables, values in seeds:
        _replay(inst, tables, values)
    seed = min(seeds, key=lambda pair: pair[1][:2])
    if compare_full:
        # Compare with a known verified plan available to both approaches.
        reference = build_model(inst, "cost", finish_limit=deadline)
        _hint_schedule(reference, inst, seed[0])
        reference.model.add(reference.cost <= seed[1][0])
        phases["full_minute_reference"], solved = _run_minute(inst, reference, 25, workers)
        if solved:
            schedules["full_minute_reference"] = solved[0]
    projection = project_schedule(inst, seed[0], seed[1][1])
    phases["window_seed"] = dict(
        schedule=_replay(inst, *seed), daily_keys=len(projection),
    )
    schedules["assembly_windows"], phases["assembly_windows"] = retime_assembly_windows(
        inst, *seed, seconds_per_window=3, workers=workers, random_seed=0,
    )
    return phases, schedules


def run_validation(
    root: Path = Path("."), *, workers: int = 4, include_case_study: bool = False,
) -> Path:
    """Run the 28-module standard and staffing stress checks with fixed budgets."""
    root = root.resolve()
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_day_planning_validation"
    folder.mkdir()
    paths = [next((root / ROOT_28 / name).glob("*.xlsx"))
             for name in ("structure", "production", "logistics")]
    inst = load_instance(*paths, "sequential")
    worker_cap = 4
    labour = inst.labour | {"assembly": inst.labour["assembly"] | {
        "core_limit": worker_cap, "temp_limit": 0,
    }}
    stressed = replace(inst, days=2, labour=labour)
    effort = sum(inst.assembly_at(module)["effort"] for module in inst.modules)
    shift = labour["assembly"]["end_min"] - labour["assembly"]["open_min"]
    if effort <= worker_cap * shift:
        raise AssertionError("Chosen stress input does not force an overnight schedule")
    summary = dict(ortools=ortools.__version__, workers=workers, seed=0,
                   source_inputs=[str(path.relative_to(root)) for path in paths], cases={})
    for label, inputs, paths in (
        ("standard_28", inst, (COST_28, FAST_28)),
        ("staff_limit_28", stressed, (FAST_28,)),
    ):
        trials, tables = _case(inputs, [load_full_schedule(root / path) for path in paths],
                               workers=workers, compare_full=True,
                               stress=label == "staff_limit_28")
        summary["cases"][label] = dict(modules=len(inputs.modules),
                                        quantum=inputs.currency_quantum, phases=trials)
        if label == "staff_limit_28":
            summary["cases"][label]["day_one_workload_proof"] = dict(
                effort_person_min=effort, available_person_min=worker_cap * shift,
            )
        detail = folder / label
        detail.mkdir()
        write_json(detail / "inputs.json", asdict(inputs))
        write_json(detail / "schedules.json", tables)
        write_json(folder / "summary.json", summary)

    validated = all("assembly_windows" in case["phases"] for case in summary["cases"].values())
    if include_case_study and validated:
        settings = case_study_benchmark("makespan")
        inst = load_instance(*(root / path for path in (
            settings.structure, settings.production, settings.logistics,
        )), settings.policy)
        known = load_full_schedule(root / settings.seed_run)
        inst = replace(inst, days=(known[1][1] + DAY - 1) // DAY)
        phases, schedules = _case(inst, [known], workers=workers, compare_full=False)
        summary["cases"]["case_study_432_smoke"] = dict(
            modules=len(inst.modules), quantum=inst.currency_quantum, phases=phases,
            input_seed=settings.seed_run.as_posix(),
        )
        write_json(folder / "case_study_432_smoke_schedules.json", schedules)
        write_json(folder / "summary.json", summary)
    return folder


def run_hinted_case_study(root: Path = Path("."), *, workers: int = 4) -> Path:
    """Retry the 432-module master using the verified incumbent projection."""
    root = root.resolve()
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = root / "results" / f"{stamp}_day_planning_hinted_master"
    folder.mkdir()
    settings = case_study_benchmark("makespan")
    inst = load_instance(*(root / path for path in (
        settings.structure, settings.production, settings.logistics,
    )), settings.policy)
    tables, values = load_full_schedule(root / settings.seed_run)
    inst = replace(inst, days=(values[1] + DAY - 1) // DAY)
    incumbent = _replay(inst, tables, values)
    result = _master(inst, inst.horizon, workers, large=True,
                     hint=project_schedule(inst, tables, values[1]))
    plan = result.pop("plan")
    if plan is not None:
        write_json(folder / "daily_candidate.json", [[list(key), val]
                                                      for key, val in plan.items() if val])
        built = build_reconstruction(inst, "cost", plan, finish_limit=inst.horizon)
        result["strict_reconstruction"], solved = _run_minute(inst, built, 12, workers)
        if solved:
            write_json(folder / "strict_schedule.json", solved[0])
    write_json(folder / "summary.json", dict(
        ortools=ortools.__version__, workers=workers, seed=0, incumbent=incumbent,
        seed_source=settings.seed_run.as_posix(), quantum=inst.currency_quantum,
        daily_master=result,
    ))
    return folder
