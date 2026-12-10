"""Construct and complete an assembly-only starting solution for Obj.2."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from ortools.sat.python import cp_model as cp

from .instance import DAY, Instance
from .model import BuiltModel
from .schedule import Tables, extract, verify
from .warm_start import load_full_schedule
from .work_windows import assembly_groups, work_windows


def assembly_seed(instance: Instance, folder: Path) -> tuple[Tables, int]:
    """Project a verified full schedule, then pack its assembly groups earlier."""
    tables, metrics = load_full_schedule(folder)
    checked = verify(instance, tables, *metrics)
    if not checked["passed"]:
        raise ValueError(f"Assembly seed failed full replay: {checked['errors'][:5]}")
    assembly = [row for row in tables["work"] if row["operation"] == "assembly"]
    staff = [row for row in tables["staff"] if row["operation"] == "assembly"]
    base = {"work": assembly, "staff": staff, "cuts": [],
            "crane_contracts": tables["crane_contracts"], "placements": tables["placements"]}
    windows, _ = work_windows(instance, placement_ramp=True)
    releases = {module.id: windows[module.id, "assembly"][0] for module in instance.modules}
    work_by_module = defaultdict(list)
    for row in assembly:
        work_by_module[row["module"]].append(row)
    placements = {row["module"]: row for row in tables["placements"]}
    packed_work, packed_placements = [], []
    completion = 0
    shift = instance.labour["assembly"]
    for modules in assembly_groups(instance).values():
        work = [row for m in modules for row in work_by_module[m.id]]
        lifts = [placements[m.id] for m in modules if m.id in placements]
        if len({row["day"] for row in work}) != 1:
            return base, metrics[1]
        first = min(row["start_min"] for row in work)
        last = max(row["end_min"] for row in work)
        earliest = max(completion, max(releases[r["module"]] + first - r["start_min"]
                                       for r in work))
        opening, closing = shift["open_min"], shift["end_min"] - (last - first)
        for row in lifts:
            crane = instance.cranes[row["crane"]]
            opening = max(opening, crane["open_min"] + first - row["start_min"])
            closing = min(closing, crane["end_min"] + first - row["end_min"])
        for day in range(earliest // DAY, instance.days):
            start = max(earliest, day * DAY + opening)
            if start <= day * DAY + closing:
                break
        else:
            return base, metrics[1]
        delta = start - first
        for source, target in ((work, packed_work), (lifts, packed_placements)):
            target.extend(row | {"day": day, "start_min": row["start_min"] + delta,
                                 "end_min": row["end_min"] + delta} for row in source)
        completion = last + delta
    if completion >= metrics[1]:
        return base, metrics[1]
    packed_staff = [
        {"operation": "assembly", "day": day, "core": shift["core_limit"],
         "temporary": shift["temp_limit"] if day * DAY < completion else 0}
        for day in range(instance.days)
    ]
    packed = base | {"work": packed_work, "placements": packed_placements,
                     "staff": packed_staff}
    checked = verify(instance, packed, None, completion, None, assembly_releases=releases)
    if not checked["passed"]:
        raise ValueError(f"Packed assembly seed failed replay: {checked['errors'][:5]}")
    return packed, completion


def install_assembly_hint(
    built: BuiltModel, instance: Instance, tables: Tables, completion: int,
    log_path: Path, time_limit_s: float,
) -> dict:
    """Complete a verified C1–C4/C9 assembly projection as a solver hint."""
    model, parts = built.model, built.parts
    releases = parts["assembly_releases"]
    checked = verify(instance, tables, None, completion, None, assembly_releases=releases)
    if not checked["passed"]:
        raise ValueError(f"Assembly hint failed replay: {checked['errors'][:5]}")
    work = {(r["module"], r["operation"], r["day"]): r for r in tables["work"]}
    shifts = {(r["operation"], r["day"]): r for r in tables["staff"]}
    cranes = {r["crane"]: r["contracted"] for r in tables["crane_contracts"]}
    placements = {(r["crane"], r["module"]) for r in tables["placements"]}
    try:
        for key, variables in parts["work"].items():
            row = work.get(key)
            values = ((1, row["start_min"], row["end_min"], row["crew"]) if row
                      else (0, instance.horizon, 0, 0))
            for name, value in zip(("active", "start", "end", "crew"), values, strict=True):
                model.add_hint(variables[name], value)
        for key, (core, temporary, _) in parts["staff"].items():
            if key[1] == 0:
                model.add_hint(core, shifts[key]["core"])
            model.add_hint(temporary, shifts[key]["temporary"])
        for crane, var in parts["contracted"].items():
            model.add_hint(var, cranes[crane])
        for (crane, _, module), (var, _, _) in parts["placements"].items():
            model.add_hint(var, int((crane, module) in placements))

        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.max_time_in_seconds = time_limit_s
        solver.parameters.fix_variables_to_their_hinted_value = True
        solver.parameters.log_search_progress = True
        solver.parameters.log_to_stdout = False
        with log_path.open("w", encoding="utf-8") as log:
            solver.log_callback = log.write
            status = solver.solve(model)
    finally:
        model.clear_hints()
    if status not in (cp.FEASIBLE, cp.OPTIMAL):
        raise ValueError(f"Fixed assembly hint returned {solver.status_name(status)}")
    checked = verify(instance, extract(instance, built, solver), None, completion, None,
                     assembly_releases=releases)
    if not checked["passed"]:
        raise ValueError(f"Completed assembly hint failed replay: {checked['errors'][:5]}")
    for index, value in enumerate(solver.response_proto.solution):
        model.add_hint(model.get_int_var_from_proto_index(index), value)
    return {"status": solver.status_name(status), "solve_time_s": solver.wall_time,
            "completion_min": completion, "verified": True}
