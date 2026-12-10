"""Calendar-aware release times and deadlines implied by C1–C10."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from .instance import DAY, Instance, Module, trip_start_windows


@dataclass(frozen=True)
class WorkCalendar:
    """Map continuous working minutes to a repeating labour window (C1–C3)."""

    opening: int
    closing: int

    @property
    def length(self) -> int:
        """Return the length of a shift, in minutes."""
        return self.closing - self.opening

    def elapsed(self, minute: int) -> int:
        """Count shift minutes before a project minute."""
        day, offset = divmod(minute, DAY)
        return day * self.length + min(self.length, max(0, offset - self.opening))

    def start(self, working_minute: int) -> int:
        """Return the start of a zero-based working minute on the project clock."""
        day, offset = divmod(working_minute, self.length)
        return day * DAY + self.opening + offset

    def finish(self, working_minutes: int) -> int:
        """Return when the given number of working minutes has elapsed."""
        return self.start(working_minutes - 1) + 1 if working_minutes else 0


def assembly_groups(inst: Instance) -> dict[tuple[int, int], list[Module]]:
    """Group modules in the slice-level order used by C9."""
    groups = defaultdict(list)
    for module in inst.modules:
        groups[module.slice, module.level].append(module)
    return dict(sorted(groups.items()))


def minimum_assembly(inst: Instance, module: Module) -> int:
    """Return the minimum working minutes for one assembly under C1 and C4."""
    data = inst.assembly_at(module)
    crew = inst.bands[module.band]["assembly_crew_limit"]
    return max(data["placement"], (data["effort"] + crew - 1) // crew)


def group_work_minutes(
    inst: Instance, modules: list[Module], *, placement_ramp: bool = False,
) -> int:
    """Bound the length of a slice-level from work, placements and crew capacity."""
    data = inst.labour["assembly"]
    crew = max(1, data["core_limit"] + data["temp_limit"])
    cranes = max(1, min(inst.crane_limit, len(inst.cranes)))
    effort = sum(inst.assembly_at(module)["effort"] for module in modules)
    placement = sum(inst.assembly_at(module)["placement"] for module in modules)
    workload = (effort + crew - 1) // crew
    if placement_ramp:
        workload = _workload_after_placement(inst, modules, effort, crew, cranes)
    return max(max(minimum_assembly(inst, module) for module in modules),
               workload, (placement + cranes - 1) // cranes)


def _workload_after_placement(
    inst: Instance, modules: list[Module], effort: int, crew: int, cranes: int,
) -> int:
    """Bound assembly work using the maximum number of crane launches over time."""
    waiting, placements = [], []
    free_crew = 0
    for module in modules:
        duration = inst.assembly_at(module)["placement"]
        limit = inst.bands[module.band]["assembly_crew_limit"]
        if duration:
            placements.append(duration)
            waiting.append(limit)
        else:
            free_crew += limit
    capacity = min(crew, free_crew + sum(waiting))
    if not placements:
        return (effort + capacity - 1) // capacity

    # Over each minimum placement length, each crane can launch at most
    # one more module. Optimistically launch the largest crews first.
    step = min(placements)
    waiting.sort(reverse=True)
    elapsed, available = 0, free_crew
    for index in range(0, len(waiting), cranes):
        available = min(capacity, available + sum(waiting[index:index + cranes]))
        if available == capacity or effort <= step * available:
            return elapsed + (effort + available - 1) // available
        effort -= step * available
        elapsed += step
    raise AssertionError("All assembly crews should be available at the last launch")


def work_windows(
    inst: Instance, finish_limit: int | None = None, *, placement_ramp: bool = False,
) -> tuple[dict[tuple[str, str], tuple[int, int]], int]:
    """Return safe work release/deadline pairs and a makespan floor under C1–C10.

    The bounds relax truck capacity, fleet contention, inter-module production
    contention and inventory. Both available shipment paths are considered.

    Parameters
    ----------
    inst : Instance
        Normalized work, transport and structure inputs.
    finish_limit : int or None
        Optional valid upper bound used in backward propagation.
    placement_ramp : bool
        Include optimistic bounds on concurrent starts of crane-placed modules.

    Returns
    -------
    dict of tuple to tuple
        Release and deadline in project minutes for each module and operation.
    int
        Earliest completion implied by the assembly chains, in project minutes.
    """
    calendars = {op: WorkCalendar(data["open_min"], data["end_min"])
                 for op, data in inst.labour.items()}
    assembly, weld = calendars["assembly"], calendars["weld"]
    horizon = inst.horizon
    # An unprepared line needs its initial setup before any plate can be ready.
    cut_ready = inst.cutting["open_min"] + inst.cutting["initial_setup_min"]
    cut_ready += inst.cutting["cut_min"]
    legs = {
        route: (data["load_min"] + data["travel_min"] + data["unload_min"],
                trip_start_windows(inst, route) if data["trucks"] else [])
        for route, data in inst.routes.items()
    }
    paths = (("FS",), ("FW", "WS"))

    def earliest_site(ready: int) -> int:
        """Find an optimistic arrival through either path at C7–C8 handoffs."""
        arrivals = []
        for path in paths:
            minute = ready
            for route in path:
                travel, windows = legs[route]
                departure = min((max(start, minute) for start, end in windows if end >= minute),
                                default=horizon + 1)
                minute = departure + travel
            arrivals.append(minute)
        return min(arrivals)

    def latest_origin(delivery: int) -> int:
        """Find the latest optimistic origin load compatible with a site deadline."""
        departures = []
        for path in paths:
            minute = delivery
            for route in reversed(path):
                travel, windows = legs[route]
                limit = minute - travel
                minute = max((min(end, limit) for start, end in windows if start <= limit),
                             default=-1)
            departures.append(minute)
        return max(departures)

    groups = assembly_groups(inst)
    lengths = {key: group_work_minutes(inst, group, placement_ramp=placement_ramp)
               for key, group in groups.items()}
    min_assembly = {m.id: minimum_assembly(inst, m) for m in inst.modules}
    arrivals = {}
    for module in inst.modules:
        band = inst.bands[module.band]
        crew = band["weld_crew_limit"]
        duration = (band["weld_person_min"] + crew - 1) // crew
        ready = weld.finish(weld.elapsed(cut_ready) + duration)
        arrivals[module.id] = earliest_site(ready)

    # Independent slice chains use distinct keys. Sequential slices share a chain.
    releases, due, earliest_finish = {}, {}, defaultdict(int)
    latest_start = defaultdict(
        lambda: assembly.elapsed(horizon if finish_limit is None else finish_limit)
    )
    for (slice_id, level), modules in groups.items():
        chain = slice_id if inst.policy == "parallel" else None
        arrival = {m.id: assembly.elapsed(arrivals[m.id]) for m in modules}
        group_start = max(earliest_finish[chain], min(arrival.values()))
        for module in modules:
            release = max(group_start, arrival[module.id])
            releases[module.id] = assembly.start(release)
        earliest_finish[chain] = max(
            group_start + lengths[slice_id, level],
            max(max(group_start, arrival[m.id]) + min_assembly[m.id] for m in modules),
        )
    for (slice_id, level), modules in reversed(groups.items()):
        chain = slice_id if inst.policy == "parallel" else None
        deadline = latest_start[chain]
        for module in modules:
            due[module.id] = (
                assembly.finish(deadline) if deadline > 0 else 0,
                latest_origin(assembly.start(deadline - min_assembly[module.id])),
            )
        latest_start[chain] -= lengths[slice_id, level]

    bounds = {}
    for module in inst.modules:
        assembly_end, load = due[module.id]
        bounds[module.id, "assembly"] = (releases[module.id], assembly_end)
        bounds[module.id, "weld"] = (cut_ready, load)
    return bounds, assembly.finish(max(earliest_finish.values(), default=0))
