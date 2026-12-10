"""Calendar-aware release times and deadlines implied by C1–C10."""

from __future__ import annotations

from collections import Counter, defaultdict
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


def _earliest_cut_supply(inst: Instance, demand: dict[str, int]) -> int:
    """Bound completion of any demanded plate subset under C5--C6.

    Parameters
    ----------
    inst : Instance
        Common cutting calendar and line parameters.
    demand : dict of str to int
        Positive quantities for the plate types in the subset.

    Returns
    -------
    int
        Earliest possible supply on the project clock, in minutes.
    """
    cut = inst.cutting
    count = sum(demand.values())
    types = len(demand)
    lines = len(inst.lines)
    cut_min, first, change = (cut[key] for key in
                              ("cut_min", "initial_setup_min", "changeover_min"))
    # For a hypothesized number of participating lines, each pays its initial
    # setup. Each additional distinct setting then needs a changeover, even
    # when the setting was introduced on an unrelated cut before this subset.
    parallel = min((count * cut_min + used * first + max(0, types - used) * change
                    + used - 1) // used for used in range(1, min(lines, count) + 1))
    # Each line has an initial setup. At least one line handles the average
    # plate count, and at least one handles the average distinct type count.
    # This also holds if the first setup was for a plate outside this subset.
    per_line_plates = (count + lines - 1) // lines
    per_line_types = (types + lines - 1) // lines
    longest = first + max(
        per_line_plates * cut_min,
        per_line_types * cut_min + (per_line_types - 1) * change,
    )
    calendar = WorkCalendar(cut["open_min"], cut["end_min"])
    return calendar.finish(max(parallel, longest))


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
        tails = [(minimum_assembly(inst, module) - placement_min, placement_min)
                 for module in modules
                 if (placement_min := inst.assembly_at(module)["placement"])]
        # Placements with at least this much work left must all finish before
        # that tail starts, even in the compressed assembly work calendar.
        tail_bound = max(((sum(span for tail, span in tails if tail >= threshold)
                           + cranes - 1) // cranes + threshold
                          for threshold, _ in tails), default=0)
        workload = max(workload, tail_bound)
    return max(max(minimum_assembly(inst, module) for module in modules),
               workload, (placement + cranes - 1) // cranes)


def _fleet_capacity_events(
    inst: Instance, earliest_factory_ready: int, *, arrivals: bool,
) -> list[tuple[int, int]]:
    """Find optimistic volume service events for an installation prefix (C7–C9)."""
    events = []
    first_warehouse = inst.horizon + 1
    for route in ("FW", "FS", "WS"):
        data = inst.routes[route]
        if not data["trucks"]:
            continue
        forward = data["load_min"] + data["travel_min"] + data["unload_min"]
        cycle = forward + data["return_min"]
        next_start = first_warehouse if route == "WS" else earliest_factory_ready
        cap = min(inst.truck_capacity, inst.storage["S"]["capacity"] if route != "FW"
                  else inst.truck_capacity)
        if route != "WS":
            cap = min(cap, inst.storage["F"]["capacity"])
        if route == "WS" and not arrivals:
            continue
        for lo, hi in trip_start_windows(inst, route):
            depart = max(lo, next_start)
            while depart <= hi:
                deliver = depart + forward
                if route == "FW":
                    first_warehouse = min(first_warehouse, deliver)
                if (arrivals and route != "FW") or (not arrivals and route != "WS"):
                    events.append((deliver if arrivals else depart, cap * data["trucks"]))
                next_start = depart + cycle
                depart = next_start
    return sorted(events)


def _volume_service_time(inst: Instance, events: list[tuple[int, int]], volume: int) -> int:
    """Find the first optimistic cumulative volume sufficient for a prefix."""
    for minute, capacity in events:
        volume -= capacity
        if volume <= 0:
            return minute
    return inst.horizon + 1


def _minimum_weld_minutes(band: dict[str, int]) -> int:
    """Return the optimistic working duration for C1 welding."""
    crew = band["weld_crew_limit"]
    return (band["weld_person_min"] + crew - 1) // crew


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

    The bounds use optimistic production and delivery windows. Both available
    shipment paths are considered, with optional fleet and placement workload
    bounds. Within-day stock and contention remain the exact model's job.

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

    def arrival_after_cut(cut_ready: int, band_name: str) -> int:
        """Propagate an optimistic cut completion through welding and transport."""
        duration = _minimum_weld_minutes(inst.bands[band_name])
        return earliest_site(weld.finish(weld.elapsed(cut_ready) + duration))

    groups = assembly_groups(inst)
    lengths = {key: group_work_minutes(inst, group, placement_ramp=placement_ramp)
               for key, group in groups.items()}
    min_assembly = {m.id: minimum_assembly(inst, m) for m in inst.modules}
    kit_ready = {m.id: _earliest_cut_supply(inst, inst.bom[m.type]) for m in inst.modules}
    arrivals = {m.id: arrival_after_cut(kit_ready[m.id], m.band) for m in inst.modules}

    # Independent slice chains use distinct keys. Sequential slices share a chain.
    releases, due, earliest_finish = {}, {}, defaultdict(int)
    prefix_demand = defaultdict(Counter)
    prefix_durations = defaultdict(set)
    prefix_volume = defaultdict(int)
    earliest_weld = defaultdict(lambda: horizon + 1)
    fastest_assembly = defaultdict(lambda: horizon + 1)
    fleet_events = {}
    cutting = inst.cutting
    cut_calendar = WorkCalendar(cutting["open_min"], cutting["end_min"])
    shortest_weld = min(_minimum_weld_minutes(inst.bands[m.band]) for m in inst.modules)
    max_crew = max(1, inst.labour["assembly"]["core_limit"]
                   + inst.labour["assembly"]["temp_limit"])
    production_cuts = {}
    if placement_ramp:
        # Check resource-calendar boundaries. Each cutoff gives a necessary
        # upper bound on cutting work that could contribute to site work so far.
        for day in range(inst.days):
            for boundary in {assembly.opening, inst.labour["assembly"]["regular_end_min"]}:
                minute = day * DAY + boundary
                latest_load = latest_origin(minute)
                latest_kit = weld.elapsed(max(0, latest_load)) - shortest_weld
                production_cuts[assembly.elapsed(minute)] = (len(inst.lines) *
                    cut_calendar.elapsed(weld.start(latest_kit)) if latest_kit >= 0 else 0)
    latest_start = defaultdict(
        lambda: assembly.elapsed(horizon if finish_limit is None else finish_limit)
    )
    for (slice_id, level), modules in groups.items():
        chain = slice_id if inst.policy == "parallel" else None
        arrival = {m.id: assembly.elapsed(arrivals[m.id]) for m in modules}
        group_start = max(earliest_finish[chain], min(arrival.values()))
        previous_work = (cutting["cut_min"] * sum(prefix_demand[chain].values())
                         + min(cutting["initial_setup_min"], cutting["changeover_min"])
                         * len(prefix_demand[chain]))
        for module in modules:
            release = max(group_start, arrival[module.id])
            releases[module.id] = assembly.start(release)
            prefix_demand[chain].update(inst.bom[module.type])
            prefix_durations[chain].add((module.band, min_assembly[module.id]))
            prefix_volume[chain] += inst.module_volume[module.type]
            min_weld = _minimum_weld_minutes(inst.bands[module.band])
            earliest_weld[chain] = min(earliest_weld[chain], weld.finish(
                weld.elapsed(kit_ready[module.id]) + min_weld))
            fastest_assembly[chain] = min(fastest_assembly[chain], min_assembly[module.id])
        last_cut = _earliest_cut_supply(inst, prefix_demand[chain])
        # Whichever kit consumes the last prefix cut still has to weld,
        # arrive, and assemble before this prefix of the chain is complete.
        last_kit_finish = min(
            assembly.elapsed(arrival_after_cut(last_cut, band)) + duration
            for band, duration in prefix_durations[chain]
        )
        latest_delivery_floor = 0
        material_work_floor = 0
        if placement_ramp:
            ready = earliest_weld[chain]
            if ready not in fleet_events:
                fleet_events[ready] = tuple(_fleet_capacity_events(inst, ready, arrivals=a)
                                            for a in (False, True))
            dispatch, deliveries = fleet_events[ready]
            last_dispatch = _volume_service_time(inst, dispatch, prefix_volume[chain])
            last_delivery = _volume_service_time(inst, deliveries, prefix_volume[chain])
            latest_delivery_floor = (assembly.elapsed(max(last_delivery,
                                                          earliest_site(last_dispatch)))
                                     + fastest_assembly[chain])
            effort = sum(inst.assembly_at(m)["effort"] for m in modules)
            # The maximum effort per cut minute is an optimistic fractional
            # packing of current-level kits after funding its predecessors.
            ratio = max((inst.assembly_at(m)["effort"] + cut_minutes - 1) // cut_minutes
                        for m in modules if (cut_minutes := cutting["cut_min"]
                                             * sum(inst.bom[m.type].values())))
            for elapsed, available in production_cuts.items():
                remaining = effort - ratio * max(0, available - previous_work)
                if remaining > 0:
                    material_work_floor = max(material_work_floor, elapsed +
                                              (remaining + max_crew - 1) // max_crew)
        earliest_finish[chain] = max(
            group_start + lengths[slice_id, level],
            max(max(group_start, arrival[m.id]) + min_assembly[m.id] for m in modules),
            last_kit_finish,
            latest_delivery_floor,
            material_work_floor,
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
        bounds[module.id, "weld"] = (kit_ready[module.id], load)
    return bounds, assembly.finish(max(earliest_finish.values(), default=0))
