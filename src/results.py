"""Persist reproducible run artifacts and regenerate plots from saved tables."""

from __future__ import annotations

import csv
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from time import sleep
from typing import Any

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

from .instance import DAY
from .progress import relative_gap
from .schedule import Tables


TABLE_HEADERS = {
    "modules": "module,type,slice,level,band,volume_vu",
    "cuts": "line,day,slot,plate,start_min,end_min",
    "work": "module,operation,day,start_min,end_min,crew",
    "staff": "operation,day,core,temporary",
    "crane_contracts": "crane,contracted",
    "placements": "crane,module,day,start_min,end_min",
    "trips": "trip,route,start_min,load_end_min,unload_start_min,arrival_min,return_end_min",
    "cargo": "trip,type,quantity,volume_vu",
    "inventory_events": "balance,key,minute,change,source",
    "inventory_profile": "balance,key,minute,balance_after,capacity",
    "midnight_stock": "location,day,minute,volume_vu",
    "costs": "category,resource,day,cost_cu",
    "resource_profile": "kind,resource,day,minute,usage,capacity",
}


def write_json(path: Path, data: Any) -> None:
    """Write JSON atomically, allowing brief Windows file-sharing conflicts."""
    pending = path.with_suffix(path.suffix + ".tmp")
    pending.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for delay in (0.05, 0.1, 0.2, 0.4, 0.8):
        try:
            pending.replace(path)
            return
        except PermissionError as error:
            # A reader or scanner can temporarily prevent replacement on Windows.
            if getattr(error, "winerror", None) not in (5, 32, 33):
                raise
            sleep(delay)
    pending.replace(path)


def write_tables(folder: Path, tables: Tables) -> None:
    """Persist schedule tables with fixed column names, including empty tables."""
    folder.mkdir(exist_ok=True)
    for table, rows in tables.items():
        with (folder / f"{table}.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=TABLE_HEADERS[table].split(","))
            writer.writeheader()
            writer.writerows(rows)


def _read(folder: Path, name: str) -> list:
    with (folder / "tables" / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def _chart(title: str, x_label: str, y_label: str, height: float = 4) -> tuple:
    figure = Figure(figsize=(10, height), layout="constrained")
    FigureCanvasAgg(figure)
    axis = figure.subplots()
    axis.set(title=title, xlabel=x_label, ylabel=y_label)
    axis.grid(alpha=0.25, axis="x")
    axis.set_axisbelow(True)
    return figure, axis


def _draw_storage(run: Path, folder: Path, inputs: dict, finish: int) -> None:
    data = _read(run, "inventory_profile")
    volume = float(inputs["volume_quantum_mm3"]) / 10**9
    for location, label in (("F", "Factory"), ("W", "Warehouse"), ("S", "Site")):
        rows = sorted(
            (r for r in data if r["balance"] == "volume" and r["key"] == location
             and int(r["minute"]) <= finish), key=lambda r: int(r["minute"]),
        )
        occupied = [0.0, *(int(r["balance_after"]) * volume for r in rows)]
        times = [0.0, *(int(r["minute"]) / DAY for r in rows), finish / DAY]
        peak = max(occupied)
        capacity = inputs["storage"][location]["capacity"] * volume
        figure, axis = _chart(f"{label} storage · peak {peak:.3f} of {capacity:g} m³",
                              "Elapsed days", "Occupied volume (m³)")
        axis.fill_between(times, occupied + [occupied[-1]], step="post",
                          color="#C4DFEE")
        axis.step(times, occupied + [occupied[-1]], where="post",
                  color="#045E92", label="Occupied")
        axis.axhline(capacity, color="#9A5A13", linestyle="--", label="Capacity")
        axis.set(xlim=(0, finish / DAY), ylim=(-0.04 * max(capacity, 1),
                                              1.14 * max(capacity, 0.01)))
        axis.legend(loc="upper right")
        figure.savefig(folder / f"inventory_{label.lower()}.png", dpi=150)


def _draw_resources(run: Path, folder: Path, inputs: dict, finish: int) -> None:
    groups = {}
    for row in _read(run, "resource_profile"):
        groups.setdefault((row["kind"], row["resource"]), []).append(row)
    staffing = defaultdict(dict)
    for row in _read(run, "staff"):
        day = int(row["day"])
        if day * DAY < finish:
            staffing[row["operation"]][day] = int(row["core"]) + int(row["temporary"])
    contracts = {r["crane"]: int(r["contracted"]) for r in _read(run, "crane_contracts")}
    route_names = {"FW": "Factory to warehouse", "FS": "Factory to site",
                   "WS": "Warehouse to site"}
    limits = {
        **{("line", name): {0: 1} for name in inputs["lines"]},
        **{("labour", name): days for name, days in staffing.items()},
        **{("crane", name): {0: used} for name, used in contracts.items()},
        **{("truck", name): {0: data["trucks"]} for name, data in inputs["routes"].items()},
    }
    labels = {"line": "Cutting line", "labour": "Labour pool", "crane": "Crane",
              "truck": "Truck pool"}
    for index, ((kind, resource), capacity) in enumerate(limits.items(), 1):
        used = {0: 0}
        used.update((int(row["minute"]), int(row["usage"]))
                    for row in groups.get((kind, resource), []))
        end = max(finish, max(used))
        used[end] = 0
        timeline = sorted(used)
        figure, axis = _chart(
            f"{labels[kind]} · {route_names.get(resource, resource)}",
            "Elapsed days", "Workers" if kind == "labour" else "Units",
        )
        axis.fill_between([minute / DAY for minute in timeline],
                          [used[minute] for minute in timeline], step="post",
                          color="#C4DFEE")
        axis.step([minute / DAY for minute in timeline], [used[minute] for minute in timeline],
                  where="post", color="#045E92", label="In use")
        days = sorted(capacity)
        axis.step([*days, end / DAY], [*(capacity[d] for d in days), capacity[days[-1]]],
                  where="post", color="#9A5A13", linestyle="--", label="Available")
        axis.set(xlim=(0, end / DAY), ylim=(-0.08, 1.15 * max(1, *capacity.values())))
        axis.yaxis.set_major_locator(MaxNLocator(integer=True))
        axis.legend(loc="upper right")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", resource).strip("_")
        figure.savefig(folder / f"resource_{index:02d}_{kind}_{slug}.png", dpi=150)


def _draw_work(
    folder: Path, modules: list[dict], work: list[dict], finish: int,
) -> None:
    groups = {r["module"]: (int(r["slice"]), int(r["level"])) for r in modules}
    by_operation = defaultdict(Counter)
    final = {}
    for row in work:
        start, end = int(row["start_min"]), int(row["end_min"])
        key = groups[row["module"]], int(row["day"])
        by_operation[row["operation"]][key] += (end - start) * int(row["crew"]) / 60
        if row["operation"] == "assembly":
            final[row["module"]] = max(end, final.get(row["module"], 0))
    days = max(1, (finish + DAY - 1) // DAY)
    order = sorted(set(groups.values()))
    for operation, cmap in (("weld", "Blues"), ("assembly", "Greens")):
        hours = np.array([[by_operation[operation][group, day] for day in range(days)]
                          for group in order])
        figure, axis = _chart(f"{operation.capitalize()} labour by slice and level",
                              "Elapsed days", "", max(4, 0.24 * len(order) + 1.4))
        view = axis.imshow(hours, aspect="auto", interpolation="nearest", cmap=cmap,
                           extent=(0, days, len(order) - 0.5, -0.5), vmin=0)
        axis.set_yticks(range(len(order)),
                        [f"Slice {s} / level {level}" for s, level in order])
        axis.tick_params(axis="y", labelsize=8)
        axis.grid(False)
        figure.colorbar(view, ax=axis, label="Person-hours per day")
        figure.savefig(folder / f"work_{operation}.png", dpi=150)

    daily = Counter((groups[module][0], (end - 1) // DAY) for module, end in final.items())
    figure, axis = _chart("Daily assembly completions", "Elapsed days", "Modules completed")
    cumulative = np.zeros(days)
    for slice_id in sorted({group[0] for group in order}):
        values = np.array([daily[slice_id, day] for day in range(days)])
        axis.bar(range(days), values, bottom=cumulative, align="edge", width=0.84,
                 label=f"Slice {slice_id}")
        cumulative += values
    axis.set_xlim(0, days)
    axis.legend(loc="upper right")
    figure.savefig(folder / "daily_completions.png", dpi=150)


def _read_events(path: Path) -> list:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def plot_search(
    run: Path, folder: Path, objective: str, currency_quantum: float, currency: str,
) -> None:
    """Plot bound history and incumbent progress from solver event logs."""
    incumbents = _read_events(run / "logs/progress.csv")
    bounds = _read_events(run / "logs/bounds.csv")
    events = defaultdict(dict)
    for row in incumbents:
        time = float(row["wall_time_s"])
        events[time]["best"] = float(row["selected_objective"])
    for row in bounds or incumbents:
        events[float(row["wall_time_s"])]["bound"] = float(row["best_bound"])
    if not events:
        return
    pointer = "minutes" if objective == "makespan" else currency
    scale = 1 if objective == "makespan" else currency_quantum
    minutes, best_series, bound_series, gaps = [], [], [], []
    best, bound = np.inf, -np.inf
    for second, values in sorted(events.items()):
        best = min(best, values.get("best", np.inf))
        bound = max(bound, values.get("bound", -np.inf))
        minutes.append(second / 60)
        best_series.append(best * scale if np.isfinite(best) else np.nan)
        bound_series.append(bound * scale if np.isfinite(bound) else np.nan)
        known = np.isfinite(best) and np.isfinite(bound)
        gaps.append(100 * relative_gap(best, bound) if known else np.nan)
    figure, axis = _chart("Incumbent and lower bound", "Solver time (minutes)", pointer)
    axis.fill_between(minutes, bound_series, best_series, step="post", color="#DFEAF0")
    if incumbents:
        axis.step(minutes, best_series, where="post", color="#045E92", linewidth=1.6,
                  label="Best solution")
    axis.step(minutes, bound_series, where="post", color="#9A5A13", linewidth=1.4,
              linestyle="--", label="Lower bound")
    axis.legend()
    figure.savefig(folder / "search_bounds.png", dpi=150)
    if incumbents:
        figure, axis = _chart("Relative optimality gap", "Solver time (minutes)", "Gap (%)")
        axis.step(minutes, gaps, where="post", color="#045E92", marker=".", markersize=3)
        figure.savefig(folder / "search_gap.png", dpi=150)


def regenerate_plots(run: Path) -> Path:
    """Draw independent resource and storage plots plus workload and search charts."""
    folder = run / "plots"
    if folder.exists() and any(folder.iterdir()):
        stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H%M%S_%f")
        folder = run / f"plots_{stamp}"
    folder.mkdir(exist_ok=True)
    inputs = json.loads((run / "inputs" / "normalized.json").read_text(encoding="utf-8"))
    summary = json.loads((run / "summary.json").read_text(encoding="utf-8"))
    work = _read(run, "work")
    finish = max(int(r["end_min"]) for r in work if r["operation"] == "assembly")
    _draw_storage(run, folder, inputs, finish)
    _draw_resources(run, folder, inputs, finish)
    _draw_work(folder, _read(run, "modules"), work, finish)

    trips = Counter(row["route"] for row in _read(run, "trips"))
    figure, axis = _chart("Dispatched trips by route", "Trips", "")
    routes = ["Factory to site", "Factory to warehouse", "Warehouse to site"]
    bars = axis.barh(routes, [trips[k] for k in ("FS", "FW", "WS")], color="#045E92")
    axis.bar_label(bars, padding=4)
    axis.set_xlim(0, 1.15 * max(1, *trips.values()))
    axis.xaxis.set_major_locator(MaxNLocator(integer=True))
    figure.savefig(folder / "trips_by_route.png", dpi=150)

    totals: dict[str, int] = {}
    for row in _read(run, "costs"):
        totals[row["category"]] = totals.get(row["category"], 0) + int(row["cost_cu"])
    scale = float(inputs["currency_quantum"])
    nonzero = [(name.replace("_", " "), value * scale)
               for name, value in totals.items() if value]
    currency = inputs.get("currency", "workbook currency")
    figure, axis = _chart("Cost breakdown", f"Cost ({currency})", "",
                          max(3, 0.35 * len(nonzero) + 1))
    if nonzero:
        labels, values = zip(*sorted(nonzero, key=lambda row: row[1]))
        axis.barh(labels, values, color="#045E92")
    figure.savefig(folder / "costs.png", dpi=150)
    objective = summary["settings"]["objective"]
    plot_search(run, folder, objective, scale, currency)
    return folder
