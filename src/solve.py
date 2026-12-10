"""Run one CP-SAT objective and save the complete run record."""

from __future__ import annotations

import csv
import hashlib
import platform
import re
import shutil
import sys
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime
from decimal import Decimal
from math import isfinite
from pathlib import Path
from time import perf_counter

import ortools
from ortools.sat.python import cp_model as cp

from .assembly_relaxation import assembly_seed, install_assembly_hint
from .case_test import direct_start_hint, plan_case_test
from .instance import load_instance
from .model import build_assembly_relaxation, build_model, hint_case_test
from .neighborhood import restrict_to_tail
from .progress import SearchProgress, relative_gap
from .results import plot_search, regenerate_plots, write_json, write_tables
from .schedule import extract, verify
from .warm_start import install_warm_start


@dataclass(frozen=True)
class RunSettings:
    """User-editable inputs, search controls, and artifact paths for one solve."""

    structure: Path
    production: Path
    logistics: Path
    notebook: Path
    results: Path = Path("results")
    policy: str = "parallel"
    objective: str = "cost"
    time_limit_s: float = 60.0
    relative_gap: float = 0.0
    absolute_gap: float = 0.0
    workers: int = 1
    seed: int = 0
    console_log: bool = False
    case_test: bool = False
    currency: str = "workbook currency"
    show_progress: bool = False
    warm_start_run: Path | None = None
    warm_start_time_limit_s: float = 120.0
    cp_model_probing_level: int | None = None
    assembly_relaxation: bool = False
    neighborhood_levels: int = 0
    neighborhood_lookback_days: int = 1
    finish_limit: int | None = None


class _Progress(cp.CpSolverSolutionCallback):
    """Write improving incumbents while CP-SAT is running."""

    def __init__(self, stream, built, search: SearchProgress) -> None:
        """Store the writer and expressions used in the callback."""
        super().__init__()
        self.stream = stream
        self.writer = csv.writer(stream)
        self.writer.writerow(["wall_time_s", "selected_objective", "best_bound",
                              "cost_cu", "completion_min"])
        self.built = built
        self.search = search
        self.first_solution_s: float | None = None

    def on_solution_callback(self) -> None:
        """Save the current incumbent and both metrics."""
        if self.first_solution_s is None:
            self.first_solution_s = self.wall_time
        self.writer.writerow([self.wall_time, self.objective_value,
                              self.best_objective_bound,
                              None if "assembly_releases" in self.built.parts
                              else self.value(self.built.cost),
                              self.value(self.built.finish)])
        self.stream.flush()
        self.search.record_solution(self.objective_value, self.best_objective_bound)


def run(settings: RunSettings, root: Path = Path(".")) -> Path:
    """Solve the chosen objective (Obj.1 or Obj.2), verify and archive the run."""
    root = root.resolve()
    start = datetime.now().astimezone()
    stamp = start.strftime("%Y-%m-%d_%H%M%S_%f")
    scope = "restricted_case_test" if settings.case_test else "reviewed_model"
    suffix = settings.objective
    if settings.assembly_relaxation:
        scope = suffix = "assembly_relaxation"
    elif settings.neighborhood_levels:
        scope = suffix = "makespan_neighborhood"
    folder = root / settings.results / f"{stamp}_{settings.structure.stem}_{suffix}"
    folder.mkdir(parents=True, exist_ok=False)
    for subfolder in ("inputs", "logs", "tables", "plots", "notebook"):
        (folder / subfolder).mkdir()
    summary = {
        "schema_version": 1,
        "run_id": folder.name,
        "started_at": start.isoformat(),
        "status": "RUNNING",
        "pipeline_status": "RUNNING",
        "search_scope": scope,
        "settings": {key: str(value) if isinstance(value, Path) else value
                     for key, value in asdict(settings).items()},
        "versions": {"python": sys.version, "ortools": ortools.__version__,
                     "platform": platform.platform()},
        "inputs": {},
        "files": [],
    }
    clock = perf_counter()
    write_json(folder / "summary.json", summary)
    with (folder / "logs/run.log").open("w", encoding="utf-8", buffering=1) as log:
        try:
            if (not all(isfinite(x) for x in (settings.time_limit_s, settings.relative_gap,
                                             settings.absolute_gap,
                                             settings.warm_start_time_limit_s))
                    or settings.time_limit_s <= 0 or settings.relative_gap < 0
                    or settings.warm_start_time_limit_s <= 0
                    or settings.absolute_gap < 0 or settings.workers < 1
                    or not 0 <= settings.seed <= 2**31 - 1):
                raise ValueError("Invalid solve time, gap, worker count, or random seed")
            if settings.case_test and settings.warm_start_run is not None:
                raise ValueError("Saved schedule warm starts require the full model")
            if settings.assembly_relaxation and (settings.case_test or
                                                 settings.objective != "makespan"):
                raise ValueError("Assembly relaxation requires a standalone makespan solve")
            if settings.assembly_relaxation and settings.finish_limit is not None:
                raise ValueError("The project completion deadline applies to full schedules")
            if (settings.neighborhood_levels < 0 or settings.neighborhood_lookback_days < 0
                    or settings.neighborhood_levels and (
                        settings.case_test or settings.assembly_relaxation
                        or settings.warm_start_run is None or settings.objective != "makespan"
                    )):
                raise ValueError("A tail neighborhood requires a full makespan warm start")
            if (settings.cp_model_probing_level is not None
                    and settings.cp_model_probing_level < 0):
                raise ValueError("CP-SAT probing level must be nonnegative")
            for name in ("notebook", "structure", "production", "logistics"):
                source = root / getattr(settings, name)
                relative = (Path("notebook") / source.name if name == "notebook" else
                            Path("inputs") / name / source.name)
                target = folder / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
                summary["inputs"][name] = {
                    "original": str(source), "snapshot": relative.as_posix(),
                    "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                }
            log.write("Loading workbook snapshots\n")
            instance = load_instance(
                *(folder / summary["inputs"][name]["snapshot"]
                  for name in ("structure", "production", "logistics")), settings.policy,
            )
            write_json(folder / "inputs/normalized.json",
                       asdict(instance) | {"currency": settings.currency})
            log.write(f"Loaded {len(instance.modules)} module instances\n")
            candidate = None
            if settings.case_test:
                candidate = plan_case_test(instance)
                write_json(folder / "inputs/case_test_plan.json", asdict(candidate))
                summary["search_restrictions"] = [
                    "One slice-level is assigned to each active day.",
                    "Cut assignments, cut times and consolidated cargo are fixed.",
                    "Each bundle is delivered and assembled on its assigned day.",
                    "Bounds apply only within this candidate set.",
                ]
                summary["test_days"] = len(set(candidate.module_day.values()))
                log.write(f"Restricted case test over {summary['test_days']} planned days\n")
            log.write("Building CP-SAT model\n")
            if settings.show_progress:
                print(f"{settings.objective}: building model. Run folder: {folder}", flush=True)
            projected = None
            if settings.assembly_relaxation and settings.warm_start_run is not None:
                seed_clock = perf_counter()
                projected = assembly_seed(instance, root / settings.warm_start_run)
                summary["assembly_seed_preparation_s"] = perf_counter() - seed_clock
            build_clock = perf_counter()
            if settings.assembly_relaxation:
                seed_cap = projected[1] if projected else None
                built = build_assembly_relaxation(instance, seed_cap)
                summary["verified_assembly_seed_cap_min"] = seed_cap
            else:
                built = build_model(instance, settings.objective, candidate,
                                    finish_limit=settings.finish_limit)
            summary["build_time_s"] = perf_counter() - build_clock
            summary["model_variables"] = len(built.model.proto.variables)
            summary["model_constraints"] = len(built.model.proto.constraints)
            summary["candidate_work_segments"] = len(built.parts["work"])
            summary["analytic_lower_bounds"] = built.parts["objective_floors"]
            log.write(built.model.model_stats() + "\n")
            invalid = built.model.validate()
            if invalid:
                raise ValueError(f"CP-SAT model validation failed: {invalid}")
            if projected:
                seed_clock = perf_counter()
                summary["warm_start"] = install_assembly_hint(
                    built, instance, *projected, folder / "logs/start_hint.log",
                    settings.warm_start_time_limit_s,
                )
                summary["warm_start_total_s"] = perf_counter() - seed_clock
                log.write(f"Assembly warm start verified: {summary['warm_start']}\n")
            elif settings.warm_start_run is not None:
                log.write(f"Completing saved warm start from {settings.warm_start_run}\n")
                seed_clock = perf_counter()
                summary["warm_start"] = install_warm_start(
                    built, instance, root / settings.warm_start_run,
                    settings.warm_start_time_limit_s, folder / "logs/start_hint.log",
                )
                summary["warm_start_total_s"] = perf_counter() - seed_clock
                log.write(f"Saved warm start verified: {summary['warm_start']}\n")
                if settings.neighborhood_levels:
                    neighborhood_clock = perf_counter()
                    summary["neighborhood"] = restrict_to_tail(
                        built, instance, settings.neighborhood_levels,
                        settings.neighborhood_lookback_days,
                    )
                    summary["neighborhood_time_s"] = perf_counter() - neighborhood_clock
                    summary["model_constraints"] = len(built.model.proto.constraints)
                    invalid = built.model.validate()
                    if invalid:
                        raise ValueError(f"CP-SAT neighborhood validation failed: {invalid}")
                    log.write(f"Restricted search: {summary['neighborhood']}\n")
            elif candidate is not None:
                try:
                    hint_case_test(built, instance, direct_start_hint(instance, candidate))
                except ValueError as error:
                    log.write(f"No constructive starting schedule: {error}\n")
                else:
                    log.write("Checking the constructive starting schedule\n")
                    starter = cp.CpSolver()
                    starter.parameters.num_workers = 1
                    starter.parameters.max_time_in_seconds = 10.0
                    starter.parameters.fix_variables_to_their_hinted_value = True
                    starter.parameters.log_search_progress = True
                    starter.parameters.log_to_stdout = False
                    with (folder / "logs/start_hint.log").open("w", encoding="utf-8") as seed_log:
                        starter.log_callback = seed_log.write
                        seeded = starter.solve(built.model)
                    summary["case_test_hint_status"] = starter.status_name(seeded)
                    built.model.clear_hints()
                    if seeded in (cp.OPTIMAL, cp.FEASIBLE):
                        for index, value in enumerate(starter.response_proto.solution):
                            built.model.add_hint(
                                built.model.get_int_var_from_proto_index(index), value,
                            )
                    log.write(f"Starting schedule status: {summary['case_test_hint_status']}\n")
            solver = cp.CpSolver()
            parameters = solver.parameters
            parameters.max_time_in_seconds = settings.time_limit_s
            parameters.relative_gap_limit = settings.relative_gap
            parameters.absolute_gap_limit = settings.absolute_gap
            parameters.num_workers = settings.workers
            if settings.cp_model_probing_level is not None:
                parameters.cp_model_probing_level = settings.cp_model_probing_level
            parameters.random_seed = settings.seed
            parameters.log_search_progress = True
            parameters.log_to_stdout = settings.console_log
            summary["ortools_parameters"] = str(parameters)
            write_json(folder / "summary.json", summary)
            log.write(f"Solving objective {settings.objective}\n")
            with ((folder / "logs/solver.log").open("w", encoding="utf-8", buffering=1)
                  as raw_log,
                  (folder / "logs/progress.csv").open("w", encoding="utf-8", newline="")
                  as progress,
                  (folder / "logs/bounds.csv").open("w", encoding="utf-8", newline="")
                  as bounds):
                def capture(message: str) -> None:
                    raw_log.write(message.rstrip("\n") + "\n")
                    if match := re.search(r"Starting search at ([\d.]+)s", message):
                        summary.setdefault("search_start_s", float(match[1]))

                is_cost = settings.objective == "cost"
                search = SearchProgress(
                    bounds, settings.objective, settings.time_limit_s, settings.relative_gap,
                    float(instance.currency_quantum) if is_cost else 1.0,
                    settings.currency if is_cost else "min", settings.show_progress,
                )
                solver.log_callback = capture
                solver.best_bound_callback = search.record_bound
                label = "stopped"
                callback = _Progress(progress, built, search)
                try:
                    status = solver.solve(built.model, callback)
                    label = solver.status_name(status)
                    if status in (cp.OPTIMAL, cp.FEASIBLE):
                        search.record_solution(solver.objective_value,
                                               solver.best_objective_bound)
                finally:
                    search.close(label)
                raw_log.write("\nFinal response\n" + solver.response_stats() + "\n")
            summary["first_solution_s"] = callback.first_solution_s
            summary["status"] = solver.status_name(status)
            summary["solve_time_s"] = solver.wall_time
            summary["best_bound"] = solver.best_objective_bound
            summary["has_solution"] = status in (cp.OPTIMAL, cp.FEASIBLE)
            log.write(f"Solver status: {summary['status']}\n")
            if summary["has_solution"]:
                value = solver.value(built.cost if settings.objective == "cost" else built.finish)
                gap = abs(value - solver.best_objective_bound)
                exact = status == cp.OPTIMAL and (
                    settings.relative_gap == settings.absolute_gap == 0
                    or (abs(value) < 2**53 and gap < 1)
                )
                final_gap = relative_gap(value, solver.best_objective_bound)
                summary.update(
                    objective_value=value, absolute_gap=gap,
                    relative_gap=final_gap,
                    relative_gap_target_met=final_gap <= settings.relative_gap,
                    exact_optimum_proven=exact,
                )
                tables = extract(instance, built, solver)
                log.write("Independently replaying schedule\n")
                if settings.assembly_relaxation:
                    verification = verify(
                        instance, tables, None, value, None,
                        assembly_releases=built.parts["assembly_releases"],
                    )
                else:
                    verification = verify(instance, tables, solver.value(built.cost),
                                          solver.value(built.finish),
                                          solver.value(built.parts["first_delivery"]))
                write_json(folder / "verification.json", verification)
                summary.update({key: value for key, value in verification.items()
                                if key != "errors"})
                summary["schedule_verified"] = summary.pop("passed")
                write_tables(folder / "tables", tables)
                if settings.assembly_relaxation:
                    plot_search(folder, folder / "plots", settings.objective, 1, "min")
                else:
                    summary["total_cost_currency"] = str(
                        Decimal(verification["total_cost_cu"])
                        * Decimal(instance.currency_quantum)
                    )
                    regenerate_plots(folder)
                if not verification["passed"]:
                    raise ValueError("Schedule verification failed. See verification.json.")
            else:
                plot_search(folder, folder / "plots", settings.objective,
                            float(instance.currency_quantum), settings.currency)
            summary["pipeline_status"] = "COMPLETE"
            log.write("Run finished\n")
        except KeyboardInterrupt:
            summary["status"] = "INTERRUPTED"
            summary["pipeline_status"] = "INTERRUPTED"
            log.write("Run interrupted\n")
            raise
        except Exception as error:
            summary["error"] = str(error)
            summary["pipeline_status"] = "ERROR"
            if summary["status"] == "RUNNING":
                summary["status"] = "ERROR"
            log.write(traceback.format_exc())
            error.add_note(f"Run artifacts: {folder}")
            raise
        finally:
            summary["total_time_s"] = perf_counter() - clock
            summary["files"] = sorted(path.relative_to(folder).as_posix()
                                      for path in folder.rglob("*") if path.is_file())
            write_json(folder / "summary.json", summary)
    return folder
