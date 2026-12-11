"""Isolate fixed decisions in 28-module minute reconstruction experiments."""

from dataclasses import replace
from datetime import datetime
from json import loads
from pathlib import Path
from platform import platform, processor, python_version
from zoneinfo import ZoneInfo

import ortools

from ..daily import project_schedule, terminal_weld_window
from ..daily_reconstruction import (
    _fix_cargo,
    _fix_cut_quantities,
    _fix_workforce,
    build_reconstruction,
)
from ..instance import Instance, load_instance
from ..model import build_model
from ..results import write_json
from ..warm_start import _hint_schedule
from .validation import _replay, _run_minute


DECISIONS = {
    "cuts": {"cut"},
    "transport": {"trips", "cargo"},
    "staffing": {"core", "temp"},
    "dates": {"start", "end", "midnight_start"},
}
TRACKED_KEYS = {"contract"}.union(*DECISIONS.values())


def terminal_weld_check(inst: Instance, plan: dict[tuple, int]) -> dict[str, int]:
    """Check whether final-day weld starts can supply the factory loading window."""
    day = inst.days - 1
    earliest = inst.labour["weld"]["open_min"]
    window = terminal_weld_window(inst)
    capacity = plan["core", "weld"] + plan.get(("temp", "weld", day), 0)
    effort = {m.type: inst.bands[m.band]["weld_person_min"] for m in inst.modules}
    required = sum(minutes * plan.get(("start", "weld", kind, day), 0)
                   for kind, minutes in effort.items())
    available = window * capacity
    return dict(day=day + 1, weld_open_min=earliest, last_loading_start_min=earliest + window,
                welders=capacity, required_person_min=required,
                available_person_min=available, shortfall_person_min=max(0, required - available))


def run_release_diagnostics(
    checkpoint_run: Path, *, workers: int = 4, seconds: float = 15,
    releases: tuple[tuple[str, ...], ...] = (
        (), ("cuts",), ("transport",), ("staffing",), ("dates",),
    ),
    planner: str = "daily",
    reference_run: Path | None = None,
    cases: tuple[str, ...] = ("standard", "four_assemblers"),
) -> Path:
    """Change only the specified commitment groups in saved cost plans."""
    inputs = checkpoint_run / "inputs"
    paths = [next(inputs.glob(pattern)) for pattern in
             ("dummy*.xlsx", "production*.xlsx", "transport*.xlsx")]
    standard = load_instance(*paths, "sequential")
    if len(standard.modules) != 28:
        raise ValueError("This experiment requires the 28-module checkpoint fixture")
    labour = standard.labour | {"assembly": standard.labour["assembly"] | {
        "core_limit": 4, "temp_limit": 0,
    }}
    stress = replace(standard, days=2, labour=labour)
    stamp = datetime.now(ZoneInfo("Asia/Tehran")).strftime("%Y-%m-%d_%H%M%S_%f")
    folder = checkpoint_run.parent / f"{stamp}_28_module_reconstruction_diagnostics"
    folder.mkdir()
    summary = dict(
        checkpoint_run=str(checkpoint_run), ortools=ortools.__version__,
        platform=platform(), cpu=processor(), python=python_version(),
        workers=workers, seed=0, time_limit_s=seconds, solve="feasibility",
        planner=planner, reference_run=str(reference_run) if reference_run else None, cases={},
    )
    instances = {"standard": standard, "four_assemblers": stress}
    for case in cases:
        inst = instances[case]
        source = checkpoint_run / case / "cost" / planner / "daily_plan.json"
        plan = {tuple(key): value for key, value in loads(source.read_text(encoding="utf-8"))}
        for operation in inst.labour:
            plan.setdefault(("core", operation), 0)
        trials = {}
        summary["cases"][case] = dict(plan=str(source), trials=trials,
                                     terminal_weld_check=terminal_weld_check(inst, plan))
        reference = None
        if reference_run is not None:
            key = "standard_28" if case == "standard" else "staff_limit_28"
            ref = loads((reference_run / "summary.json").read_text(encoding="utf-8"))
            values = ref["cases"][key]["phases"]["assembly_windows"]["verification"]
            saved = loads((reference_run / key / "schedules.json").read_text(encoding="utf-8"))
            reference = saved["assembly_windows"]
            _replay(inst, reference, (values["total_cost_cu"], values["completion_min"],
                                      values["first_site_delivery_min"]))
            expected = [c for c in inst.cranes if plan.get(("contract", c), 0)]
            observed = [row["crane"] for row in reference["crane_contracts"] if row["contracted"]]
            if (len(expected) == len(observed) == 1 and expected != observed
                    and inst.cranes[expected[0]] == inst.cranes[observed[0]]):
                rename = {expected[0]: observed[0], observed[0]: expected[0]}
                for name in ("crane_contracts", "placements"):
                    reference[name] = [row | {"crane": rename.get(row["crane"], row["crane"])}
                                       for row in reference[name]]
        for released in releases:
            changes = set(released)
            if not changes <= DECISIONS.keys():
                raise ValueError(f"Unknown commitment groups {changes - DECISIONS.keys()}")
            label = "_and_".join(released) or "strict"
            if not released:
                built = build_reconstruction(inst, "cost", plan)
            else:
                built = (build_model(inst, "cost") if "dates" in changes else
                         build_reconstruction(inst, "cost", plan, strict=False))
                if "cuts" not in changes:
                    _fix_cut_quantities(built, inst, plan)
                if "transport" not in changes:
                    _fix_cargo(built, inst, plan)
                if "staffing" not in changes:
                    _fix_workforce(built, plan)
                for key, contract in built.parts["contracted"].items():
                    built.model.add(contract == plan.get(("contract", key), 0))
            # Ask the minute solver for existence under the same physics and finish day.
            built.model.clear_objective()
            if reference:
                _hint_schedule(built, inst, reference)
            record, solved = _run_minute(inst, built, seconds, workers)
            if solved:
                tables, (_, finish, _) = solved
                projected = project_schedule(inst, tables, finish)
                deltas = [
                    [key, plan.get(key, 0), projected.get(key, 0)]
                    for key in sorted(plan.keys() | projected.keys())
                    if plan.get(key, 0) != projected.get(key, 0)
                    and key[0] in TRACKED_KEYS
                ]
                open_keys = set().union(*(DECISIONS[group] for group in changes))
                frozen = [row for row in deltas if row[0][0] not in open_keys]
                if frozen:
                    raise ValueError(f"Reconstruction changed fixed daily commitments: {frozen}")
                write_json(folder / f"{case}_{label}_schedule.json", tables)
                write_json(folder / f"{case}_{label}_changes.json", deltas)
                record["changed_daily_entries"] = len(deltas)
            trials[label] = record
            write_json(folder / "summary.json", summary)
            print(f"{case} {label}: {record['status']}", flush=True)
    return folder
