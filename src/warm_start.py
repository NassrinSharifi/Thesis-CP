"""Translate and verify a saved schedule against the full CP-SAT encoding."""

from __future__ import annotations

from collections import defaultdict, deque
from csv import DictReader
from json import loads
from pathlib import Path

from ortools.sat.python import cp_model as cp

from .instance import Instance
from .model import BuiltModel
from .schedule import Tables, extract, verify


def _match(supply: list, demand: list) -> dict:
    """Match interchangeable units in event order, allowing same-minute use (C10)."""
    stock = defaultdict(deque)
    pending = iter(sorted(supply))
    item = next(pending, None)
    result = {}
    for minute, kind, consumer in sorted(demand):
        while item is not None and item[0] <= minute:
            _, produced_kind, producer = item
            stock[produced_kind].append(producer)
            item = next(pending, None)
        if not stock[kind]:
            raise ValueError(f"No available {kind} for {consumer} at minute {minute}")
        result[consumer] = stock[kind].popleft()
    return result


def _hint_permutation(
    model: cp.CpModel, switches: dict[str, cp.IntVar], name: str,
    source: list[tuple], target: list[tuple], padding: tuple,
) -> None:
    """Route a known plate or cargo permutation by alternating each input/output cycle."""
    if len(source) <= 1:
        return
    size = 1 << (len(source) - 1).bit_length()
    positions = defaultdict(deque)
    filler = [padding] * (size - len(source))
    for index, payload in enumerate([*target, *filler]):
        positions[payload].append(index)
    mapping = [positions[payload].popleft() for payload in [*source, *filler]]

    def route(mapping: list[int], prefix: str) -> None:
        """Assign the switches and recurse on the two smaller permutations."""
        if len(mapping) == 2:
            model.add_hint(switches[prefix], int(mapping[0] == 0))
            return
        inverse = [0] * len(mapping)
        for start, end in enumerate(mapping):
            inverse[end] = start
        color = [-1] * len(mapping)
        for start in range(len(mapping)):
            if color[start] >= 0:
                continue
            color[start] = 0
            stack = [start]
            while stack:
                node = stack.pop()
                for neighbor in (node ^ 1, inverse[mapping[node] ^ 1]):
                    if color[neighbor] < 0:
                        color[neighbor] = 1 - color[node]
                        stack.append(neighbor)
        inner = [[], []]
        for pair in range(len(mapping) // 2):
            first = 2 * pair
            half = color[first]
            model.add_hint(switches[f"{prefix}_{pair}_enter"], 1 - half)
            model.add_hint(switches[f"{prefix}_{pair}_leave"], 1 - color[inverse[first]])
            inner[half].append(mapping[first] // 2)
            inner[1 - half].append(mapping[first + 1] // 2)
        for half in range(2):
            route(inner[half], f"{prefix}_{half}")

    route(mapping, name)


def load_full_schedule(folder: Path) -> tuple[Tables, tuple[int, int, int]]:
    """Load the operational tables and the expected objectives from one run."""
    summary = loads((folder / "summary.json").read_text(encoding="utf-8"))
    tables = {}
    numeric = {"day", "slice", "level", "slot", "crew", "core", "temporary",
               "contracted", "quantity", "volume_vu"}
    for name in ("modules", "cuts", "work", "staff", "crane_contracts",
                 "placements", "trips", "cargo"):
        with (folder / "tables" / f"{name}.csv").open(encoding="utf-8", newline="") as file:
            tables[name] = [
                {key: int(value) if key in numeric or key.endswith("_min") else value
                 for key, value in row.items()}
                for row in DictReader(file)
            ]
    return tables, (summary["total_cost_cu"], summary["completion_min"],
                    summary["first_site_delivery_min"])


def match_shipments(inst: Instance, tables: Tables, first: dict, last: dict) -> tuple:
    """Match interchangeable weld, warehouse and installation units under C7–C10."""
    trips = {row["trip"]: row for row in tables["trips"]}
    loads = {trip: [] for trip in trips}
    for row in tables["cargo"]:
        loads[row["trip"]].extend([row["type"]] * row["quantity"])
    factory, warehouse, site = [], [], []
    for trip, cargo in loads.items():
        departure, arrival = trips[trip]["start_min"], trips[trip]["arrival_min"]
        route = trips[trip]["route"]
        for index, kind in enumerate(cargo):
            token = (trip, index)
            (warehouse if route == "WS" else factory).append((departure, kind, token))
            if route != "FW":
                site.append((arrival, kind, token))
    modules = inst.modules
    welds = _match([(last[m.id, "weld"], m.type, m.id) for m in modules], factory)
    incoming = _match(
        [(trips[trip]["arrival_min"], kind, (trip, index))
         for trip, cargo in loads.items() if trips[trip]["route"] == "FW"
         for index, kind in enumerate(cargo)], warehouse,
    )
    delivered = _match(site, [(first[m.id, "assembly"], m.type, m.id) for m in modules])
    origins = {mid: incoming.get(token, token) for mid, token in delivered.items()}
    weld_source = {mid: welds[token] for mid, token in origins.items()}
    return trips, loads, delivered, origins, weld_source


def _transport_hints(built: BuiltModel, inst: Instance, tables: Tables,
                     first: dict, last: dict) -> dict:
    """Match welds and trips to installations and hint consolidated cargo (C7–C10)."""
    trips, loads, delivered, origins, weld_source = match_shipments(inst, tables, first, last)

    module_type = {m.id: m.type for m in inst.modules}
    model, parts = built.model, built.parts
    count = len(inst.modules)
    width = count + 1
    disabled = (0, inst.horizon * width + count)
    for mid, token in delivered.items():
        via = trips[token[0]]["route"] == "WS"
        factory_load, delivery, via_var, _, _ = parts["shipments"][mid]
        model.add_hint(via_var, int(via))
        model.add_hint(factory_load, trips[origins[mid][0]]["start_min"])
        model.add_hint(delivery, trips[token[0]]["arrival_min"])
    for route, assignments in parts["shipment_assignments"].items():
        route_trips = sorted(
            (t for t in trips if trips[t]["route"] == route),
            key=lambda trip: (trips[trip]["start_min"], trip),
        )
        tokens = delivered if route != "FW" else origins
        owners = {token: mid for mid, token in tokens.items()}
        assigned = {}
        output = []
        index = 0
        for trip in route_trips:
            group = index
            departure = trips[trip]["start_min"]
            for cargo_index, kind in enumerate(loads[trip]):
                mid = owners[trip, cargo_index]
                volume = inst.module_volume[kind]
                assigned[mid] = (group, departure)
                output.append((volume, width * departure + group))
                row = parts["trips"][route, index]
                for key, value in (
                    ("carries", 1), ("active", int(index == group)),
                    ("start", departure), ("group", group), ("volume", volume),
                ):
                    model.add_hint(row[key], value)
                index += 1
        for position in range(index, count):
            row = parts["trips"][route, position]
            for key, value in (("carries", 0), ("active", 0), ("start", inst.horizon),
                               ("group", count), ("volume", 0)):
                model.add_hint(row[key], value)
        source = []
        for mid, var in assignments.items():
            group, departure = assigned.get(mid, (count, inst.horizon))
            model.add_hint(var, group)
            source.append(disabled if group == count else
                          (inst.module_volume[module_type[mid]], width * departure + group))
        output.extend([disabled] * (count - index))
        _hint_permutation(model, parts["route_switches"][route],
                          f"{route}_manifest", source, output, disabled)
    return weld_source


def _hint_schedule(built: BuiltModel, inst: Instance, tables: Tables) -> None:
    """Hint all operational decisions and the matching witnesses in C1–C12."""
    model, parts = built.model, built.parts
    work = {(r["module"], r["operation"], r["day"]): r for r in tables["work"]}
    first, last = {}, {}
    for (mid, op, _), row in work.items():
        first[mid, op] = min(first.get((mid, op), inst.horizon), row["start_min"])
        last[mid, op] = max(last.get((mid, op), 0), row["end_min"])
    weld_source = _transport_hints(built, inst, tables, first, last)
    for (mid, op, day), variables in parts["work"].items():
        source = weld_source[mid] if op == "weld" else mid
        row = work.get((source, op, day))
        values = (1, row["start_min"], row["end_min"], row["crew"]) if row else (
            0, inst.horizon, 0, 0)
        for key, value in zip(("active", "start", "end", "crew"), values, strict=True):
            model.add_hint(variables[key], value)
    for row in tables["staff"]:
        core, temp, _ = parts["staff"][row["operation"], row["day"]]
        if row["day"] == 0:
            model.add_hint(core, row["core"])
        model.add_hint(temp, row["temporary"])
    for row in tables["crane_contracts"]:
        model.add_hint(parts["contracted"][row["crane"]], row["contracted"])
    placements = {(r["crane"], r["module"]) for r in tables["placements"]}
    for (crane, _, mid), (active, _, _) in parts["placements"].items():
        model.add_hint(active, int((crane, mid) in placements))

    lines = {label: index for index, label in enumerate(parts["cutting_lines"])}
    types = {label: index for index, label in enumerate(parts["cutting_types"])}
    cuts = sorted(tables["cuts"], key=lambda r: (lines[r["line"]], r["start_min"]))
    for variables, row in zip(parts["cutting_sequence"], cuts, strict=True):
        for field, value in (("line", lines[row["line"]]), ("day", row["day"]),
                             ("plate", types[row["plate"]]), ("start", row["start_min"]),
                             ("end", row["end_min"])):
            model.add_hint(variables[field], value)
    kits = parts["plate_kits"]
    matched = _match(
        [(r["end_min"], r["plate"], index) for index, r in enumerate(cuts)],
        [(first[weld_source[mid], "weld"], plate, (mid, index))
         for mid, kit in kits.items() for index, (plate, _) in enumerate(kit)],
    )
    width = inst.horizon + 1
    target = []
    for mid, kit in kits.items():
        # The indexed encoding orders any repeated copies within a kit by
        # cut position. Interchanging those copies preserves the stock flow.
        by_plate = defaultdict(list)
        for index, (plate, _) in enumerate(kit):
            by_plate[plate].append(matched[mid, index])
        ready = {plate: iter(sorted(indices)) for plate, indices in by_plate.items()}
        for plate, var in kit:
            finish = cuts[next(ready[plate])]["end_min"]
            model.add_hint(var, finish)
            target.append((types[plate] * width + finish,))
    if "plate_switches" in parts:
        source = [(types[r["plate"]] * width + r["end_min"],) for r in cuts]
        _hint_permutation(model, parts["plate_switches"], "plate_matching",
                          source, target, (len(types) * width,))


def install_warm_start(
    built: BuiltModel, inst: Instance, folder: Path, time_limit_s: float, log_path: Path,
) -> dict:
    """Verify, complete, and install a full hint without fixing production decisions."""
    tables, expected = load_full_schedule(folder)
    checked = verify(inst, tables, *expected)
    if not checked["passed"]:
        raise ValueError(f"Saved warm start failed replay: {checked['errors'][:5]}")
    solver = cp.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.max_time_in_seconds = time_limit_s
    solver.parameters.fix_variables_to_their_hinted_value = True
    solver.parameters.log_search_progress = True
    solver.parameters.log_to_stdout = False
    built.model.clear_hints()
    try:
        _hint_schedule(built, inst, tables)
        with log_path.open("w", encoding="utf-8") as log:
            solver.log_callback = log.write
            status = solver.solve(built.model)
    finally:
        built.model.clear_hints()
    if status not in (cp.OPTIMAL, cp.FEASIBLE):
        raise ValueError(
            f"Fixed warm-start completion returned {solver.status_name(status)}"
        )
    actual = tuple(solver.value(expr) for expr in
                   (built.cost, built.finish, built.parts["first_delivery"]))
    checked = verify(inst, extract(inst, built, solver), *actual)
    if actual != expected or not checked["passed"]:
        raise ValueError(f"Completed warm start failed replay: {actual} vs {expected}, "
                         f"{checked['errors'][:5]}")
    for index, value in enumerate(solver.response_proto.solution):
        built.model.add_hint(built.model.get_int_var_from_proto_index(index), value)
    return {"status": solver.status_name(status), "solve_time_s": solver.wall_time,
            "hinted_variables": len(solver.response_proto.solution),
            "cost_cu": actual[0], "completion_min": actual[1], "verified": True}
