"""Restricted all-module case-study test for the reviewed CP-SAT model."""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass

from .instance import DAY, Instance


@dataclass(frozen=True)
class CaseTestPlan:
    """Fixed task days, earliest cuts, and consolidated loads for a test run."""

    module_day: dict[str, int]
    cuts: list[dict]
    kit_plates: dict[str, list[tuple[str, int]]]
    bundles: list[dict]


def plan_case_test(instance: Instance) -> CaseTestPlan:
    """Prepare a reduced candidate set that includes every installation.

    A level's modules share a planned day. Individual fabrication and truck
    loads progress through each buffer throughout that day. Both routes
    remain available for every consolidated load.
    """
    groups = defaultdict(list)
    for module in instance.modules:
        groups[module.slice, module.level].append(module)
    if instance.policy != "sequential":
        raise ValueError("The case test needs sequential slices")
    if max(instance.cutting["end_min"],
           *(row["end_min"] for row in instance.labour.values())) >= DAY:
        raise ValueError("The case test requires production and work to finish before midnight")
    daily = [groups[key] for key in sorted(groups)]
    if len(daily) > instance.days:
        raise ValueError(f"The case test needs at least {len(daily)} days")

    module_day, cuts, kit_plates, bundles = {}, [], {}, []
    setting = dict.fromkeys(instance.lines)
    cut = instance.cutting
    for day, modules in enumerate(daily):
        offset = day * DAY
        demand = Counter()
        for module in modules:
            module_day[module.id] = day
            demand.update(instance.bom[module.type])
        plate_volume = sum(instance.plate_volume[p] * count for p, count in demand.items())
        day_bundles: list[dict] = []
        largest = max(instance.module_volume[m.type] for m in modules)
        limit = min(instance.truck_capacity, instance.storage["S"]["capacity"],
                    max(largest, instance.storage["F"]["capacity"] - plate_volume))
        for module in sorted(modules, key=lambda m: (-instance.module_volume[m.type], m.id)):
            size = instance.module_volume[module.type]
            if size > limit or size > instance.storage["F"]["capacity"]:
                raise ValueError(f"Module {module.id} exceeds a truck or buffer limit")
            bundle = next((b for b in day_bundles if b["volume"] + size
                           <= limit), None)
            if bundle is None:
                bundle = dict(day=day, modules=[], volume=0)
                day_bundles.append(bundle)
            bundle["modules"].append(module.id)
            bundle["volume"] += size
        bundles.extend(day_bundles)

        # Cut types needed for the first bundle first, keeping repetitions
        # adjacent where possible. Assign each fixed cut to a single kit.
        types = {m.id: m.type for m in modules}
        plate_users: dict[str, list[str]] = defaultdict(list)
        for bundle in day_bundles:
            for mid in bundle["modules"]:
                kit_plates[mid] = []
                for plate, amount in instance.bom[types[mid]].items():
                    plate_users[plate].extend([mid] * amount)
        clock = dict.fromkeys(instance.lines, offset + cut["open_min"])
        slots = Counter()
        for plate, users in plate_users.items():
            setup = {
                line: 0 if previous == plate else
                cut["initial_setup_min"] if previous is None else cut["changeover_min"]
                for line, previous in setting.items()
            }
            line = min(clock, key=lambda lane: (clock[lane] + setup[lane], lane))
            for index, mid in enumerate(users):
                start = clock[line]
                end = start + cut["cut_min"] + (setup[line] if index == 0 else 0)
                cuts.append(dict(line=line, day=day, slot=slots[line], plate=plate,
                                 start=start, end=end))
                kit_plates[mid].append((plate, end))
                clock[line] = end
                slots[line] += 1
            setting[line] = plate
        if max(clock.values()) > offset + cut["end_min"]:
            raise ValueError(f"Fixed cuts extend past the cutting shift on day {day}")
    return CaseTestPlan(module_day, cuts, kit_plates, bundles)


def direct_start_hint(instance: Instance, plan: CaseTestPlan) -> dict:
    """Construct a direct-delivery incumbent for the restricted case test.

    Advance one factory load at a time and overlap site work with later loads.
    Simultaneous staff and crane occupancy is reserved explicitly. The CP-SAT
    feasibility pass verifies the resulting decision hints before use.
    """
    labour = instance.labour
    route = instance.routes["FS"]
    if not route["trucks"]:
        raise ValueError("A direct-route starting schedule requires direct trucks")
    cranes = [c for c, data in instance.cranes.items()
              if not instance.fixed_cranes or data["fixed"]][:instance.crane_limit]
    people = {op: data["core_limit"] + data["temp_limit"] for op, data in labour.items()}
    if not all(people.values()):
        raise ValueError("A starting schedule needs both labour pools")
    work, trips, placements = {}, {}, {}
    modules = {module.id: module for module in instance.modules}
    loaded_day = None
    trucks = [0] * route["trucks"]
    forward = route["load_min"] + route["travel_min"] + route["unload_min"]

    def crew_size(effort: int, maximum: int) -> int:
        return next(crew for crew in range(min(effort, maximum), 0, -1) if effort % crew == 0)

    for index, bundle in enumerate(plan.bundles):
        day = bundle["day"]
        offset = day * DAY
        if day != loaded_day:
            loaded_day = day
            free = {op: [offset + labour[op]["open_min"]] * count
                    for op, count in people.items()}
            crane_free = {c: offset + instance.cranes[c]["open_min"] for c in cranes}
            occupying = []
            released = offset + instance.cutting["open_min"]

        welded = []
        for mid in sorted(bundle["modules"],
                          key=lambda m: max(t for _, t in plan.kit_plates[m])):
            module = modules[mid]
            band = instance.bands[module.band]
            effort = band["weld_person_min"]
            crew = crew_size(effort, min(band["weld_crew_limit"], people["weld"]))
            duration = effort // crew
            available = free["weld"]
            available.sort()
            start = max(released, available[crew - 1], *(t for _, t in plan.kit_plates[mid]))
            end = start + duration
            if end > offset + labour["weld"]["end_min"]:
                raise ValueError(f"Welding start schedule exceeds shift on day {day}")
            work[mid, "weld", day] = (start, end, crew)
            available[:crew] = [end] * crew
            welded.append(end)

        vehicle = min(range(len(trucks)), key=trucks.__getitem__)
        start = max(max(welded), trucks[vehicle],
                    offset + labour["assembly"]["open_min"] + route["unload_min"] - forward)
        volume = bundle["volume"]
        while sum(v for end, v in occupying if end > start + forward) + volume > (
                instance.storage["S"]["capacity"]):
            start = min(end for end, _ in occupying if end > start + forward) - forward
        arrival = start + forward
        if (start + route["load_min"] > offset + instance.cutting["regular_end_min"]
                or arrival > offset + labour["assembly"]["regular_end_min"]):
            raise ValueError(f"Direct start schedule exceeds handling shifts on day {day}")
        trucks[vehicle] = arrival + route["return_min"]
        trips["FS", index] = (start, arrival, trucks[vehicle])
        released = start

        for mid in bundle["modules"]:
            module = modules[mid]
            data = instance.assembly_at(module)
            maximum = min(instance.bands[module.band]["assembly_crew_limit"],
                          people["assembly"])
            allowed = [crew for crew in range(1, maximum + 1)
                       if data["effort"] % crew == 0 and data["effort"] // crew >= data["placement"]]
            if not allowed:
                raise ValueError(f"No crew size supports placement for {mid}")
            crew = max(allowed)
            available = free["assembly"]
            available.sort()
            start = max(arrival, available[crew - 1])
            delta = data["placement"]
            if delta:
                eligible = [c for c in crane_free if instance.cranes[c]["lift"]
                            >= instance.module_volume[module.type]
                            and max(start, crane_free[c]) + delta
                            <= offset + instance.cranes[c]["end_min"]]
                if not eligible:
                    raise ValueError(f"No crane slot in the starting schedule for {mid}")
                crane = min(eligible, key=crane_free.__getitem__)
                start = max(start, crane_free[crane])
                crane_free[crane] = start + delta
                placements[crane, day, mid] = 1
            end = start + data["effort"] // crew
            if end > offset + labour["assembly"]["end_min"]:
                raise ValueError(f"Assembly start schedule exceeds shift on day {day}")
            work[mid, "assembly", day] = (start, end, crew)
            available[:crew] = [end] * crew
            occupying.append((end, instance.module_volume[module.type]))
    return {"work": work, "trips": trips, "placements": placements, "cranes": cranes}
