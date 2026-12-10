"""Event-based material balances and midnight holding (C10–C11)."""

from __future__ import annotations

from collections import defaultdict

from ortools.sat.python import cp_model as cp

from .instance import DAY, Instance


def _later_midnights(
    model: cp.CpModel, instance: Instance, minute: cp.IntVar, name: str,
) -> cp.LinearExpr:
    """Count end-of-day boundaries at or after a stock event (C11a)."""
    positive = model.new_int_var(0, instance.horizon - 1, f"{name}_before")
    earlier = model.new_int_var(0, instance.days - 1, f"{name}_earlier_midnights")
    model.add_max_equality(positive, [0, minute - 1])
    model.add_division_equality(earlier, positive, DAY)
    return instance.days - earlier


def add_inventory(model: cp.CpModel, instance: Instance, parts: dict) -> dict:
    """Constrain C10 occupancy intervals and return C11 volume-nights.

    Each plate and module occupies half-open intervals through its route.
    Pairing copies of a type with eventual users preserves all aggregate C10
    schedules because copies are interchangeable. The holding rate is
    constant by location, so C11 can sum the midnight contributions of
    interval endpoints. The checker reconstructs all original daily balances.
    """
    occupancy = defaultdict(list)
    holding = defaultdict(list)
    cached_weights = {}

    def charge(location: str, time, change: int, name: str, active=None) -> None:
        if not change or not instance.storage[location]["holding"]:
            return
        if time.index not in cached_weights:
            cached_weights[time.index] = _later_midnights(model, instance, time, name)
        weight = cached_weights[time.index]
        if active is not None:
            paid = model.new_int_var(0, instance.days, f"{name}_active_midnights")
            model.add(paid == weight).only_enforce_if(active)
            model.add(paid == 0).only_enforce_if(~active)
            weight = paid
        holding[location].append((weight, change))

    def occupy(location: str, start, end, volume: int, name: str, active=None) -> None:
        length = model.new_int_var(0, instance.horizon, f"{name}_duration")
        if active is None:
            interval = model.new_interval_var(start, length, end, name)
        else:
            interval = model.new_optional_interval_var(start, length, end, active, name)
        occupancy[location].append((interval, volume))
        charge(location, start, volume, f"{name}_in", active)
        charge(location, end, -volume, f"{name}_out", active)

    for module in instance.modules:
        mid = module.id
        weld_start = parts["endpoints"][mid, "weld"][0]
        ass_end = parts["endpoints"][mid, "assembly"][1]
        volume = instance.module_volume[module.type]
        factory_load, delivered, via, warehouse_in, warehouse_out = parts["shipments"][mid]
        for index, (plate, cut_end) in enumerate(parts["plate_kits"][mid]):
            occupy("F", cut_end, weld_start, instance.plate_volume[plate],
                   f"{mid}_plate_{index}")
        occupy("F", weld_start, factory_load, volume, f"{mid}_factory")
        occupy("S", delivered, ass_end, volume, f"{mid}_site")
        if warehouse_in is not None:
            occupy("W", warehouse_in, warehouse_out, volume, f"{mid}_warehouse", via)

    for location, entries in occupancy.items():
        intervals, volumes = zip(*entries)
        model.add_cumulative(intervals, volumes, instance.storage[location]["capacity"])

    volume_nights = {}
    for location, changes in holding.items():
        amounts, coefficients = zip(*changes)
        limit = instance.storage[location]["capacity"] * instance.days
        total = model.new_int_var(0, limit, f"holding_{location}_volume_nights")
        model.add(total == cp.LinearExpr.weighted_sum(amounts, coefficients))
        volume_nights[location] = total
    return volume_nights
