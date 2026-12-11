"""Within-day material and workload relaxation for the daily planner, R30–R34."""

from bisect import bisect_left
from collections import defaultdict

from ortools.sat.python import cp_model as cp

from ..instance import DAY, ROUTES, Instance
from ..work_windows import assembly_groups


def _trip_parts(
    inst: Instance, model: cp.CpModel, decisions: dict, arcs: dict, ends: list[int],
) -> dict:
    """Split daily route counts by compatible departure and receipt buckets (R33)."""
    flow, energy = defaultdict(list), defaultdict(list)
    for key, windows in arcs.items():
        route, _, _ = key
        origin, destination = ROUTES[route]
        data = inst.routes[route]
        trucks = data["trucks"]
        forward = data["load_min"] + data["travel_min"] + data["unload_min"]
        cycle = forward + data["return_min"]
        capacity = min([inst.truck_capacity] + [inst.storage[location]["capacity"]
                       for location in (origin, destination) if location in {"F", "S"}])
        pieces = {}
        for lo, hi in windows:
            while lo <= hi:
                departure = bisect_left(ends, lo)
                arrival = bisect_left(ends, lo + forward)
                last = min(hi, ends[departure], ends[arrival] - forward)
                first, _ = pieces.get((departure, arrival), (lo, last))
                pieces[departure, arrival] = first, last
                lo = last + 1

        count = decisions["trips", *key]
        cargo = {kind: decisions["cargo", *key, kind] for kind in inst.type_demand
                 if ("cargo", *key, kind) in decisions}
        trip_parts, cargo_parts = [], defaultdict(list)
        for (departure, arrival), (lo, hi) in pieces.items():
            name = f"{route}_{departure}_{arrival}"
            trips = model.new_int_var(0, trucks * (1 + (hi - lo) // cycle),
                                      f"checkpoint_trips_{name}")
            trip_parts.append(trips)
            load = {}
            for kind, daily in cargo.items():
                qty = model.new_int_var(
                    0, daily.proto.domain[1], f"checkpoint_cargo_{name}_{kind}",
                )
                cargo_parts[kind].append(qty)
                flow["out", origin, kind, departure].append(qty)
                flow["in", destination, kind, arrival].append(qty)
                load[kind] = qty
            model.add(sum(load.values()) >= trips)
            model.add(sum(inst.module_volume[kind] * qty for kind, qty in load.items())
                      <= capacity * trips)
            last_bucket = min(len(ends) - 1, bisect_left(ends, hi + cycle))
            for slot in range(departure, last_bucket + 1):
                left, right = ends[slot - 1] if slot else 0, ends[slot]
                overlap = min(max(0, min(start + cycle, right) - max(start, left))
                              for start in (lo, hi))
                if overlap:
                    energy[route, slot].append(overlap * trips)
        model.add(sum(trip_parts) == count)
        for kind, parts in cargo_parts.items():
            model.add(sum(parts) == cargo[kind])
    for (route, slot), parts in energy.items():
        left = ends[slot - 1] if slot else 0
        model.add(sum(parts) <= (ends[slot] - left) * inst.routes[route]["trucks"])
    return flow


def add_checkpoints(
    inst: Instance, minutes: tuple[int, ...], days: range, limit: int, model: cp.CpModel,
    decisions: dict, arcs: dict, cohorts: dict,
) -> None:
    """Keep the daily interface and add necessary subday conditions (R30–R34)."""
    if minutes != tuple(sorted(set(minutes))) or not all(0 < t < DAY for t in minutes):
        raise ValueError("Checkpoints must be distinct, increasing minutes within a day")

    ends, slices = [], {}
    for day in days:
        start = len(ends)
        offset = day * DAY
        # Keep day boundaries for the existing event convention, even on a capped last day.
        ends.extend(offset + t for t in (*minutes, DAY))
        slices[day] = range(start, len(ends))
    flow = _trip_parts(inst, model, decisions, arcs, ends)
    activity = {}
    recipes = defaultdict(list)
    for kind in inst.type_demand:
        for plate, count in inst.bom[kind].items():
            recipes[plate].append((kind, count))

    def split(key: tuple, slots: range) -> None:
        """Distribute a daily count or workload among its checkpoint buckets (R30)."""
        if key not in decisions:
            return
        daily = decisions[key]
        label = "_".join(map(str, key))
        parts = [model.new_int_var(0, daily.proto.domain[1], f"checkpoint_{label}_{slot}")
                 for slot in slots]
        for slot, part in zip(slots, parts):
            activity[*key[:-1], slot] = part
        model.add(sum(parts) == daily)

    for day, slots in slices.items():
        for plate in inst.plate_demand:
            split(("cut", plate, day), slots)
        for cohort in cohorts:
            for event in ("start", "end", "effort"):
                split((event, *cohort, day), slots)
    placements = defaultdict(list)
    for key in decisions:
        if key[0] == "placement":
            slots = slices[key[-1]]
            split(key, slots)
            length = inst.assembly_at(cohorts[key[2:-1]][0])["placement"]
            for slot in slots:
                placements[key[1], slot].append(length * activity[*key[:-1], slot])

    # Starts include events at the checkpoint; work counts only elapsed minutes.
    started, finished, effort = {}, {}, {}
    stock = defaultdict(int)
    groups = assembly_groups(inst)
    for day, slots in slices.items():
        offset = day * DAY
        for slot in slots:
            left = ends[slot - 1] if slot else 0
            right = ends[slot]
            work, releases, completions = (defaultdict(list) for _ in range(3))
            wip, volume = defaultdict(list), defaultdict(list)
            for cohort, members in cohorts.items():
                op, kind = cohort[0], cohort[-1]
                start, end, credit = (activity.get((event, *cohort, slot), 0)
                                      for event in ("start", "end", "effort"))
                n = len(members)
                starts = model.new_int_var(0, n, f"checkpoint_started_{cohort}_{slot}")
                finishes = model.new_int_var(0, n, f"checkpoint_finished_{cohort}_{slot}")
                sample = members[0]
                per_module = (inst.assembly_at(sample)["effort"] if op == "assembly"
                              else inst.bands[sample.band]["weld_person_min"])
                credited = model.new_int_var(0, n * per_module,
                                             f"checkpoint_credited_{cohort}_{slot}")
                model.add(starts == started.get(cohort, 0) + start)
                model.add(finishes == finished.get(cohort, 0) + end)
                model.add(credited == effort.get(cohort, 0) + credit)
                model.add(per_module * finishes <= credited)
                model.add(credited <= per_module * starts)
                started[cohort], finished[cohort], effort[cohort] = starts, finishes, credited
                releases[op, kind].append(start)
                completions[op, kind].append(end)
                work[op].append(credit)
                wip["F" if op == "weld" else "S", kind].append(starts - finishes)
                if op == "assembly" and inst.assembly_at(sample)["placement"]:
                    assigned = []
                    for crane in inst.cranes:
                        key = ("placement", crane, *cohort, slot)
                        if key in activity:
                            assigned.append(activity[key])
                    model.add(sum(assigned) == start)

            for op, shift in inst.labour.items():
                time = max(0, min(right, limit, offset + shift["end_min"])
                           - max(left, offset + shift["open_min"]))
                model.add(sum(work[op]) <= time * (decisions["core", op]
                                                   + decisions["temp", op, day]))

            # Keep the duration of every lift starting after each checkpoint in
            # that crane's remaining calendar. Earlier lifts may still occupy it.
            assembly = inst.labour["assembly"]
            for crane, resource in inst.cranes.items():
                ceiling = min(limit, offset + min(assembly["end_min"], resource["end_min"]))
                opening = offset + max(assembly["open_min"], resource["open_min"])
                remaining = max(0, ceiling - max(left, opening))
                later = sum(term for future in slots if future >= slot
                            for term in placements[crane, future])
                model.add(later <= remaining * decisions["contract", crane])

            cut = inst.cutting
            available = max(0, min(right, limit, offset + cut["end_min"])
                            - max(left, offset + cut["open_min"]))
            # A cut completed in this bucket may have begun in the preceding bucket.
            carry = 0 if left <= offset + cut["open_min"] else cut["cut_min"] - 1
            model.add(cut["cut_min"] * sum(activity["cut", plate, slot]
                                           for plate in inst.plate_demand)
                      <= len(inst.lines) * (available + carry))

            for plate, amount in inst.plate_demand.items():
                used = sum(quantity * sum(releases["weld", kind])
                           for kind, quantity in recipes[plate])
                key = "plate", plate
                balance = model.new_int_var(0, amount, f"checkpoint_plate_{plate}_{slot}")
                model.add(balance == stock[key] + activity["cut", plate, slot] - used)
                stock[key] = balance
                volume["F"].append(inst.plate_volume[plate] * balance)
            for kind, amount in inst.type_demand.items():
                factory = sum(completions["weld", kind]) - sum(flow["out", "F", kind, slot])
                warehouse = sum(flow["in", "W", kind, slot]) - sum(flow["out", "W", kind, slot])
                site = sum(flow["in", "S", kind, slot]) - sum(releases["assembly", kind])
                for location, change in (("F", factory), ("W", warehouse), ("S", site)):
                    key = location, kind
                    balance = model.new_int_var(0, amount, f"checkpoint_{location}_{kind}_{slot}")
                    model.add(balance == stock[key] + change)
                    stock[key] = balance
                    volume[location].append(
                        inst.module_volume[kind] * (balance + sum(wip[location, kind])),
                    )
            if right % DAY:
                for location, data in inst.storage.items():
                    model.add(sum(volume[location]) <= data["capacity"])

            prev_key = None
            for group, members in groups.items():
                if prev_key and (inst.policy == "sequential" or group[0] == prev_key[0]):
                    active = model.new_bool_var(f"checkpoint_level_active_{group}_{slot}")
                    these = {("assembly", *group, m.type) for m in members}
                    prior = {("assembly", *prev_key, m.type) for m in groups[prev_key]}
                    model.add(sum(started[key] for key in these) <= len(members) * active)
                    model.add(
                        sum(finished[key] for key in prior) == len(groups[prev_key]),
                    ).only_enforce_if(active)
                prev_key = group
