"""Trip assignment by interchangeable module (C7–C10)."""

from __future__ import annotations

from ortools.sat.python import cp_model as cp

from .instance import Instance, trip_start_windows
from .permutation import add_permutation


def _route(
    model: cp.CpModel, inst: Instance, route: str, enabled: dict, windows: list,
    parts: dict,
) -> tuple[dict, dict, dict, list, int]:
    """Pack each route manifest into consecutive trip groups with a free order."""
    data = inst.routes[route]
    forward = data["load_min"] + data["travel_min"] + data["unload_min"]
    round_trip = forward + data["return_min"]
    n = len(inst.modules)
    width = n + 1
    no_payload = inst.horizon * width + n
    maximum_module = max(inst.module_volume.values())
    ceiling = min(inst.truck_capacity, maximum_module)

    start_domain = cp.Domain.from_intervals([*windows, (inst.horizon, inst.horizon)])
    starts, assignments, trips = {}, {}, {}
    sent, loaded, truck_intervals, prices = [], [], [], []
    for module in inst.modules:
        mid, flag = module.id, enabled[module.id]
        start = model.new_int_var_from_domain(start_domain, f"{mid}_{route}_load")
        group = model.new_int_var(0, n, f"{mid}_{route}_trip")
        model.add(start < inst.horizon).only_enforce_if(flag)
        model.add(start == inst.horizon).only_enforce_if(~flag)
        model.add(group < n).only_enforce_if(flag)
        model.add(group == n).only_enforce_if(~flag)
        sent.append((inst.module_volume[module.type] * flag, width * start + group))
        starts[mid], assignments[mid] = start, group

    prior = None
    for index in range(n):
        name = f"{route}_{index}"
        carries = model.new_bool_var(f"{name}_carries")
        first = model.new_bool_var(f"{name}_trip_start")
        model.add_implication(first, carries)
        start = model.new_int_var_from_domain(start_domain, f"{name}_start")
        model.add(start < inst.horizon).only_enforce_if(carries)
        model.add(start == inst.horizon).only_enforce_if(~carries)
        group = model.new_int_var(index if prior is None else 0, n, f"{name}_group")
        model.add(group == index).only_enforce_if(first)
        model.add(group == n).only_enforce_if(~carries)
        volume = model.new_int_var(0, ceiling, f"{name}_volume")
        model.add(volume >= carries)
        model.add(volume == 0).only_enforce_if(~carries)
        total = model.new_int_var(0, inst.truck_capacity, f"{name}_trip_load")
        model.add(total == volume).only_enforce_if(first)
        model.add(total == 0).only_enforce_if(~carries)
        if prior is None:
            model.add(first == carries)
        else:
            model.add_implication(carries, prior["carries"])
            model.add(start >= prior["start"])
            continuing = [carries, ~first]
            model.add(group == prior["group"]).only_enforce_if(continuing)
            model.add(start == prior["start"]).only_enforce_if(continuing)
            model.add(total == prior["total"] + volume).only_enforce_if(continuing)
        prior = dict(carries=carries, start=start, group=group, total=total)

        # A continuation is a cargo slot on its leader's truck, so only
        # leaders occupy the fleet and incur the trip tariff.
        arrival = model.new_int_var(0, inst.horizon, f"{name}_arrival")
        model.add(arrival == start + forward * carries)
        end = model.new_int_var(0, inst.horizon + data["return_min"], f"{name}_end")
        model.add(end == arrival + data["return_min"] * carries)
        truck_intervals.append(model.new_optional_interval_var(
            start, round_trip, end, first, name))
        trips[route, index] = dict(active=first, start=start, arrival=arrival, end=end,
                                   carries=carries, group=group, volume=volume)
        prices.append(data["price"] * first)
        loaded.append((volume, width * start + group))

    parts.setdefault("route_switches", {})[route] = add_permutation(
        model, sent, loaded, (maximum_module, no_payload),
        (0, no_payload), f"{route}_manifest",
    )
    model.add_cumulative(truck_intervals, [1] * n, data["trucks"])
    return trips, assignments, starts, prices, forward


def add_transport(model: cp.CpModel, inst: Instance, parts: dict) -> list:
    """Choose trip times and whole-module loads using exact manifests.

    Within each type the complete welding histories can be relabeled in the
    order in which the interchangeable modules are shipped and installed.
    No other welding constraint distinguishes those module identities.
    """
    trips, prices = {}, []
    assignments, starts, forward = {}, {}, {}
    via = {m.id: model.new_bool_var(f"{m.id}_via_warehouse") for m in inst.modules}
    for route, data in inst.routes.items():
        windows = trip_start_windows(inst, route)
        enabled = {mid: ~flag if route == "FS" else flag for mid, flag in via.items()}
        if not windows or not data["trucks"]:
            for flag in enabled.values():
                model.add_bool_or([~flag])
            continue
        slots, assignments[route], starts[route], fees, forward[route] = _route(
            model, inst, route, enabled, windows, parts)
        trips.update(slots)
        prices.extend(fees)

    deliveries, shipments = [], {}
    for module in inst.modules:
        mid = module.id
        factory = model.new_int_var(0, inst.horizon, f"{mid}_origin_load")
        site = model.new_int_var(0, inst.horizon, f"{mid}_site_unload")
        deliveries.append(site)
        model.add(factory >= parts["endpoints"][mid, "weld"][1])
        model.add(site <= parts["endpoints"][mid, "assembly"][0])
        if "FS" in starts:
            direct = starts["FS"][mid]
            model.add(factory == direct).only_enforce_if(~via[mid])
            model.add(site == direct + forward["FS"]).only_enforce_if(~via[mid])
        warehouse_in, warehouse_out = None, None
        if {"FW", "WS"} <= starts.keys():
            warehouse_in = model.new_int_var(0, inst.horizon, f"{mid}_warehouse_unload")
            warehouse_out = starts["WS"][mid]
            first_leg = starts["FW"][mid]
            model.add(factory == first_leg).only_enforce_if(via[mid])
            model.add(warehouse_in == first_leg + forward["FW"]).only_enforce_if(via[mid])
            model.add(warehouse_in <= warehouse_out).only_enforce_if(via[mid])
            model.add(site == warehouse_out + forward["WS"]).only_enforce_if(via[mid])
        shipments[mid] = (factory, site, via[mid], warehouse_in, warehouse_out)
    first = model.new_int_var(0, inst.horizon, "first_site_delivery")
    model.add_min_equality(first, deliveries)
    parts.update(trips=trips, first_delivery=first, shipments=shipments,
                 shipment_assignments=assignments)
    return prices
