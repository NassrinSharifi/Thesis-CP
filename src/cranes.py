"""First-placement crane choice and daily equipment tariffs (C4 and C12)."""

from __future__ import annotations

from collections import defaultdict

from ortools.sat.python import cp_model as cp

from .instance import DAY, Instance


def add_cranes(
    model: cp.CpModel, inst: Instance, parts: dict, *, charge_costs: bool = True,
) -> list:
    """Reserve each placement once, on the day its assembly actually starts."""
    contracts, placements, intervals = {}, {}, defaultdict(list)
    usages, prices = defaultdict(list), []
    for crane, data in inst.cranes.items():
        hired = model.new_bool_var(f"{crane}_hired")
        contracts[crane] = hired
        if inst.fixed_cranes:
            model.add(hired == data["fixed"])
        prices.append(hired * data["contract"])
    model.add(sum(contracts.values()) <= inst.crane_limit)

    for module in inst.modules:
        delta = inst.assembly_at(module)["placement"]
        if not delta:
            continue
        mid = module.id
        start = parts["endpoints"][mid, "assembly"][0]
        work = parts["work"]
        spans = [work[mid, "assembly", day]["duration"]
                 if (mid, "assembly", day) in work else 0
                 for day in range(inst.days)]
        valid_days = [day for day, span in enumerate(spans) if not isinstance(span, int)]
        if len(valid_days) == 1:
            day = valid_days[0]
            model.add(spans[day] >= delta)
        else:
            day = model.new_int_var(0, inst.days - 1, f"{mid}_placement_day")
            model.add_division_equality(day, start, DAY)
            duration = model.new_int_var(delta, DAY, f"{mid}_placement_segment")
            model.add_element(day, spans, duration)

        selected = []
        end = start + delta
        for crane, data in inst.cranes.items():
            if (inst.module_volume[module.type] > data["lift"]
                    or delta > data["end_min"] - data["open_min"]):
                continue
            name = f"{crane}_{mid}"
            active = model.new_bool_var(f"{name}_placement")
            model.add_implication(active, contracts[crane])
            model.add(start >= DAY * day + data["open_min"]).only_enforce_if(active)
            model.add(end <= DAY * day + data["end_min"]).only_enforce_if(active)
            intervals[crane].append(model.new_optional_fixed_size_interval_var(
                start, delta, active, name))
            key = crane, day if isinstance(day, int) else None, mid
            placements[key] = (active, start, delta)
            selected.append(active)
            if not charge_costs:
                continue
            usages[crane].append((day, active))
            prices.append(delta * data["operating"] * active)
            if data["overtime"]:
                late = model.new_int_var(0, inst.horizon + delta, f"{name}_late")
                model.add_max_equality(late, [0, end - DAY * day - data["regular_end_min"]])
                clipped = model.new_int_var(0, delta, f"{name}_late_clipped")
                model.add_min_equality(clipped, [delta, late])
                premium = model.new_int_var(0, delta, f"{name}_premium")
                model.add(premium == clipped).only_enforce_if(active)
                model.add(premium == 0).only_enforce_if(~active)
                prices.append(data["overtime"] * premium)
        model.add_exactly_one(selected)

    for crane, data in inst.cranes.items():
        model.add_no_overlap(intervals[crane])
        selected = usages[crane]
        if not data["daily"] or not selected:
            continue
        if all(isinstance(day, int) for day, _ in selected):
            by_day = defaultdict(list)
            for day, flag in selected:
                by_day[day].append(flag)
            for day, flags in by_day.items():
                used = model.new_bool_var(f"{crane}_{day}_used")
                model.add_max_equality(used, flags)
                prices.append(data["daily"] * used)
            continue
        # A placement implies a used day. Conversely, each used day must
        # point to a real placement through its witness index.
        sentinel = inst.days
        used_days = [model.new_bool_var(f"{crane}_{d}_used") for d in range(sentinel)]
        active_days = []
        for number, (day, assigned) in enumerate(selected):
            index = model.new_int_var(0, sentinel, f"{crane}_{number}_active_day")
            model.add(index == day).only_enforce_if(assigned)
            model.add(index == sentinel).only_enforce_if(~assigned)
            model.add_element(index, [*used_days, 1], 1)
            active_days.append(index)
        for day, used in enumerate(used_days):
            witness = model.new_int_var(0, len(active_days), f"{crane}_{day}_witness")
            model.add_element(witness, [*active_days, sentinel],
                              sentinel - (sentinel - day) * used)
            prices.append(data["daily"] * used)
    parts.update(placements=placements, contracted=contracts)
    return prices
