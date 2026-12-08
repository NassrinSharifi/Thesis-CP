"""Event-based material balances and midnight holding (C10–C11)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from ortools.sat.python import cp_model as cp

from .instance import DAY, ROUTES, Instance


@dataclass(frozen=True)
class Event:
    """A C10 event with a constant change and optional activation."""

    minute: cp.IntVar | cp.LinearExpr
    change: int
    active: cp.IntVar | bool


def add_inventory(model: cp.CpModel, instance: Instance, parts: dict) -> dict:
    """Add type and volume reservoirs and return C11 midnight snapshots."""
    events = defaultdict(list)

    def post(key: tuple, minute, change: int, active=True) -> None:
        if change:
            events[key].append(Event(minute, change, active))

    for cut in parts["cuts"].values():
        for plate, flag in cut["plates"].items():
            post(("plate", plate), cut["end"], 1, flag)
            post(("volume", "F"), cut["end"], instance.plate_volume[plate], flag)

    for module in instance.modules:
        weld_start, weld_end = parts["endpoints"][module.id, "weld"]
        ass_start, ass_end = parts["endpoints"][module.id, "assembly"]
        volume = instance.module_volume[module.type]
        kit_volume = 0
        for plate, quantity in instance.bom[module.type].items():
            post(("plate", plate), weld_start, -quantity)
            kit_volume += quantity * instance.plate_volume[plate]
        post(("volume", "F"), weld_start, volume - kit_volume)
        post(("F", module.type), weld_end, 1)
        post(("S", module.type), ass_start, -1)
        post(("volume", "S"), ass_end, -volume)

    for (route, _), trip in parts["trips"].items():
        origin, destination = ROUTES[route]
        for module, bits in trip["bits"].items():
            for exponent, flag in enumerate(bits):
                count = 2**exponent
                volume = count * instance.module_volume[module]
                post((origin, module), trip["start"], -count, flag)
                post((destination, module), trip["arrival"], count, flag)
                post(("volume", origin), trip["start"], -volume, flag)
                post(("volume", destination), trip["arrival"], volume, flag)

    midnight = {}
    for (kind, key), entries in events.items():
        if kind == "volume":
            capacity = instance.storage[key]["capacity"]
        elif kind == "plate":
            capacity = instance.plate_demand[key]
        else:
            capacity = instance.type_demand[key]
        model.add_reservoir_constraint_with_active(
            [entry.minute for entry in entries],
            [entry.change for entry in entries],
            [entry.active for entry in entries],
            0, capacity,
        )

    for location, data in instance.storage.items():
        entries = events["volume", location]
        for day in range(instance.days):
            boundary = (day + 1) * DAY
            charges = []
            for index, entry in enumerate(entries):
                happened = model.new_bool_var(f"midnight_{location}_{day}_{index}")
                model.add(entry.minute <= boundary).only_enforce_if(happened)
                if entry.active is True:
                    model.add(entry.minute > boundary).only_enforce_if(~happened)
                else:
                    model.add_implication(happened, entry.active)
                    model.add(entry.minute > boundary).only_enforce_if(
                        [~happened, entry.active],
                    )
                charges.append(entry.change * happened)
            occupied = model.new_int_var(0, data["capacity"], f"stock_{location}_{day}")
            model.add(occupied == sum(charges))
            midnight[location, day] = occupied
    return midnight
