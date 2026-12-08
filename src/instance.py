"""Load workbook data and derive the integer inputs in formulation §§1.1–1.2."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from openpyxl import load_workbook


DAY = 1440
ROUTES = {"FW": ("F", "W"), "FS": ("F", "S"), "WS": ("W", "S")}


@dataclass(frozen=True)
class Module:
    """One installation instance (K), with its type, slice and level."""

    id: str
    type: str
    slice: int
    level: int
    band: str


@dataclass(frozen=True)
class Instance:
    """Normalized input parameters and derived indices for the reviewed model."""

    origin: str
    days: int
    volume_quantum_mm3: str
    currency_quantum: str
    policy: str
    modules: list[Module]
    bom: dict[str, dict[str, int]]
    plate_volume: dict[str, int]
    module_volume: dict[str, int]
    plate_demand: dict[str, int]
    type_demand: dict[str, int]
    labour: dict[str, dict[str, int]]
    bands: dict[str, dict[str, int]]
    assembly: dict[str, dict[str, int]]
    cutting: dict[str, int]
    lines: dict[str, dict[str, int]]
    cranes: dict[str, dict[str, int]]
    crane_limit: int
    fixed_cranes: bool
    routes: dict[str, dict[str, int]]
    storage: dict[str, dict[str, int]]
    truck_capacity: int

    @property
    def horizon(self) -> int:
        """Return the planning horizon h in minutes."""
        return self.days * DAY

    def assembly_at(self, module: Module) -> dict[str, int]:
        """Return the level-by-band effort and placement parameters."""
        return self.assembly[f"{module.level}:{module.band}"]


class InputError(ValueError):
    """An input workbook contains a missing or invalid value."""


class SheetRow:
    """Read typed values with workbook, sheet and row diagnostics."""

    def __init__(self, path: Path, sheet: str, index: int, values: dict) -> None:
        """Store the Excel location and values."""
        self.location = f"{path.name} / {sheet} / row {index}"
        self.values = values

    def get(self, name: str) -> Any:
        """Return a required value."""
        value = self.values.get(name)
        if value is None or value == "":
            raise InputError(f"{self.location}: missing {name}")
        return value

    def label(self, name: str) -> str:
        """Return a normalized Excel identifier."""
        return str(self.get(name)).strip()

    def number(self, name: str, minimum: int = 0) -> Decimal:
        """Read a finite numeric value bounded below by minimum."""
        value = self.get(name)
        try:
            result = Decimal(str(value))
        except InvalidOperation as error:
            raise InputError(f"{self.location}: {name} must be numeric") from error
        if not result.is_finite() or result < minimum:
            raise InputError(f"{self.location}: {name} must be at least {minimum}")
        return result

    def units(
        self, name: str, quantum: Decimal = Decimal(1), minimum: int = 0,
        *, excel_precision: bool = False,
    ) -> int:
        """Convert an Excel value into an exact count of input quanta."""
        value = self.number(name) / quantum
        rounded = value.to_integral_value()
        tolerance = Decimal("1e-12") if excel_precision else Decimal(0)
        if abs(value - rounded) > tolerance or rounded < minimum:
            raise InputError(
                f"{self.location}: {name} must be a multiple of {quantum} "
                f"and at least {minimum} quanta"
            )
        return int(rounded)


def _read(path: Path) -> dict[str, list[SheetRow]]:
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        result = {}
        for sheet in workbook:
            rows = iter(sheet.values)
            headers = next(rows, ())
            fields = [str(value).strip() for value in headers if value is not None]
            if len(fields) != len(set(fields)):
                raise InputError(f"{path.name} / {sheet.title}: duplicate column")
            result[sheet.title] = [
                SheetRow(path, sheet.title, index, {
                    str(key).strip(): value
                    for key, value in zip(headers, values) if key is not None
                })
                for index, values in enumerate(rows, 2)
                if any(value is not None and value != "" for value in values)
            ]
        return result
    finally:
        workbook.close()


def _rows(book: dict, name: str) -> list[SheetRow]:
    if name not in book:
        raise InputError(f"Missing worksheet {name!r}")
    return book[name]


def _indexed(rows: list[SheetRow], key: str) -> dict[str, SheetRow]:
    result = {}
    for row in rows:
        label = row.label(key)
        if not label or label in result:
            raise InputError(f"{row.location}: empty or duplicate {key} {label!r}")
        result[label] = row
    return result


def _one(book: dict, sheet: str) -> SheetRow:
    rows = _rows(book, sheet)
    if len(rows) != 1:
        raise InputError(f"{sheet}: expected exactly one data row")
    return rows[0]


def _time_window(row: SheetRow) -> dict[str, int]:
    window = {name: row.units(name) for name in ("open_min", "regular_end_min", "end_min")}
    if not 0 <= window["open_min"] < window["regular_end_min"] <= window["end_min"] <= DAY:
        raise InputError(f"{row.location}: invalid daily shift")
    return window


def _costs(row: SheetRow, quantum: Decimal, *names: str) -> dict[str, int]:
    return {name: row.units(name, quantum) for name in names}


def _structure(
    path: Path, thickness: Decimal, quantum: Decimal,
) -> tuple[dict, dict, dict, list, int]:
    raw = _read(path)
    plate_rows = _indexed(_rows(raw, "Steel Plates"), "Plate index")
    groups, plate_volume = {}, {}
    for plate, row in plate_rows.items():
        group = row.label("identical plate type index (group by area)")
        volume = row.number("total area (mm2)") * thickness / quantum
        integer = volume.to_integral_value()
        # Allow only arithmetic noise from decimal area values written by Excel.
        if integer <= 0 or abs(volume - integer) > Decimal("0.000001") / quantum:
            raise InputError(f"{row.location}: plate volume needs a finer volume quantum")
        if group in plate_volume and plate_volume[group] != integer:
            raise InputError(f"{row.location}: volumes differ within plate type {group}")
        plate_volume[group] = int(integer)
        groups[plate] = group

    rows = _rows(raw, "Modules (for a half)")
    if not rows:
        raise InputError(f"{path.name}: no modules")
    bom, module_volume = {}, {}
    layout, totals = [], {}
    for row in rows:
        module = row.label("Type")
        level = row.units("installation order index")
        total = row.units("Total number in structure", minimum=1)
        volume = row.units("module volume (mm3)", quantum, 1)
        edges = [key for key, value in row.values.items()
                 if key.lower().startswith("edge ") and value not in (None, "")]
        if not edges:
            raise InputError(f"{row.location}: module {module} has no plate references")
        try:
            counts = dict(Counter(groups[row.label(key)] for key in edges))
        except KeyError as error:
            raise InputError(f"{row.location}: unknown plate reference {error}") from error
        if module in bom and (bom[module], module_volume[module], totals[module]) != (
            counts, volume, total,
        ):
            raise InputError(f"{row.location}: inconsistent data for module type {module}")
        bom[module], module_volume[module], totals[module] = counts, volume, total
        layout.append((module, level))

    ratios = set()
    for module, count in Counter(module for module, _ in layout).items():
        slices, remainder = divmod(totals[module], count)
        if remainder or not slices:
            raise InputError(f"{path.name}: invalid full-structure count for {module}")
        ratios.add(slices)
    if len(ratios) != 1:
        raise InputError(f"{path.name}: full counts imply different slice counts")
    return bom, module_volume, plate_volume, layout, ratios.pop()


def load_instance(
    structure: Path, production: Path, logistics: Path, policy: str,
) -> Instance:
    """Load the selected workbooks into parameters for formulation §§1.1–1.2."""
    if policy not in {"sequential", "parallel"}:
        raise InputError("Slice policy must be sequential or parallel")
    prod, log = _read(production), _read(logistics)
    settings = _one(prod, "Project")
    vq = settings.number("volume_quantum_mm3")
    cq = settings.number("currency_quantum")
    thickness = settings.number("plate_thickness_mm")
    if min(vq, cq, thickness) <= 0:
        raise InputError(f"{settings.location}: quanta and plate thickness must be positive")
    m3_per_quantum = vq / Decimal(10**9)
    origin = settings.get("origin_date")
    if isinstance(origin, datetime):
        origin = origin.date()
    try:
        origin = date.fromisoformat(str(origin)).isoformat()
    except ValueError as error:
        raise InputError(f"{settings.location}: use YYYY-MM-DD for origin_date") from error

    bom, volumes, plates, layout, slices = _structure(structure, thickness, vq)
    bands, ranges = {}, {}
    for key, row in _indexed(_rows(prod, "Volume bands"), "band").items():
        ranges[key] = (row.units("lower_m3", m3_per_quantum),
                       row.units("upper_m3_exclusive", m3_per_quantum, 1))
        bands[key] = {name: row.units(name, minimum=1) for name in
                      ("weld_person_min", "weld_crew_limit", "assembly_crew_limit")}
    previous_end = 0
    for lower, upper in sorted(ranges.values()):
        if upper <= lower or lower < previous_end:
            raise InputError(f"{production.name} / Volume bands: ranges overlap or are empty")
        previous_end = upper

    assembly = {}
    for row in _rows(prod, "Assembly"):
        level, band = row.units("level"), row.label("band")
        key = f"{level}:{band}"
        if key in assembly or band not in bands:
            raise InputError(f"{row.location}: duplicate level/band or unknown band")
        effort = row.units("assembly_person_min", minimum=1)
        placement = row.units("placement_min")
        if placement > effort:
            raise InputError(f"{row.location}: placement exceeds total assembly effort")
        assembly[key] = {"effort": effort, "placement": placement}

    modules, demand = [], Counter()
    for index, (module, level) in enumerate(layout, 1):
        matches = [key for key, (lo, hi) in ranges.items() if lo <= volumes[module] < hi]
        if len(matches) != 1:
            raise InputError(f"{production.name} / Volume bands: no band for {module}")
        band = matches[0]
        if f"{level}:{band}" not in assembly:
            raise InputError(f"{production.name} / Assembly: missing level {level}, band {band}")
        for slice_no in range(1, slices + 1):
            modules.append(Module(f"S{slice_no}-M{index}", module, slice_no, level, band))
        for plate, count in bom[module].items():
            demand[plate] += count * slices
    for level in {module.level for module in modules}:
        needs_crane = {bool(assembly[f"{level}:{m.band}"]["placement"])
                       for m in modules if m.level == level}
        if len(needs_crane) > 1:
            raise InputError(f"{production.name} / Assembly: inconsistent crane use at level {level}")

    labour = {}
    for key, row in _indexed(_rows(prod, "Labour"), "operation").items():
        labour[key] = _time_window(row) | {
            "core_limit": row.units("core_limit"), "temp_limit": row.units("temp_limit"),
        } | _costs(row, cq, "hire", "regular", "temp", "overtime")
    if set(labour) != {"weld", "assembly"}:
        raise InputError(f"{production.name} / Labour: expected weld and assembly")

    cut = _one(prod, "Cutting")
    cutting = _time_window(cut) | {
        "cut_min": cut.units("cut_min", minimum=1),
        "initial_setup_min": cut.units("initial_setup_min"),
        "changeover_min": cut.units("changeover_min"),
    }
    lines = {k: _costs(row, cq, "daily", "operating", "overtime")
             for k, row in _indexed(_rows(prod, "Lines"), "line").items()}
    if not lines:
        raise InputError(f"{production.name} / Lines: supply at least one line")
    cranes = {}
    for key, row in _indexed(_rows(prod, "Cranes"), "crane").items():
        cranes[key] = _time_window(row) | {
            "lift": row.units("lift_m3", m3_per_quantum, 1),
            "fixed": 0,
        } | _costs(row, cq, "contract", "daily", "operating", "overtime")
        fixed_value = row.values.get("fixed_contracted")
        if fixed_value is not None:
            if row.units("fixed_contracted") not in {0, 1}:
                raise InputError(f"{row.location}: fixed_contracted must be 0 or 1")
            cranes[key]["fixed"] = row.units("fixed_contracted")
        elif settings.label("crane_mode") == "fixed":
            raise InputError(f"{row.location}: missing fixed_contracted")
    mode = settings.label("crane_mode")
    if mode not in {"fixed", "choose"}:
        raise InputError(f"{settings.location}: crane_mode must be fixed or choose")
    limit = settings.units("crane_limit")
    if mode == "fixed" and sum(crane["fixed"] for crane in cranes.values()) > limit:
        raise InputError(f"{settings.location}: fixed cranes exceed crane_limit")

    routes = {}
    for key, row in _indexed(_rows(log, "Routes"), "route").items():
        routes[key] = {
            "trucks": row.units("trucks"),
            "load_min": row.units("load_min", minimum=1),
            "unload_min": row.units("unload_min", minimum=1),
            "travel_min": row.units("travel_min"),
            "return_min": row.units("return_min"),
            "price": row.units("price", cq),
        }
    if set(routes) != set(ROUTES):
        raise InputError(f"{logistics.name} / Routes: expected FW, FS and WS")
    storage = {k: {"capacity": row.units("capacity_m3", m3_per_quantum),
                   "holding": row.units("holding_per_m3_night", cq / m3_per_quantum)}
               for k, row in _indexed(_rows(log, "Storage"), "location").items()}
    if set(storage) != {"F", "W", "S"}:
        raise InputError(f"{logistics.name} / Storage: expected F, W and S")
    truck = _one(log, "Truck")
    return Instance(
        origin, settings.units("horizon_days", minimum=1), str(vq), str(cq), policy,
        modules, bom, {key: plates[key] for key in demand}, volumes, dict(demand),
        dict(Counter(module.type for module in modules)), labour, bands, assembly,
        cutting, lines, cranes, limit, mode == "fixed", routes, storage,
        truck.units("capacity_m3", m3_per_quantum, 1),
    )


def trip_start_windows(instance: Instance, route: str) -> list[tuple[int, int]]:
    """Compute inclusive loading-start ranges for C7d."""
    origin, destination = ROUTES[route]
    data = instance.routes[route]
    forward = data["load_min"] + data["travel_min"] + data["unload_min"]
    latest = instance.horizon - forward
    windows = [(0, latest)] if latest >= 0 else []
    for active, shift, left, right in (
        (origin == "F", instance.cutting, 0, -data["load_min"]),
        (destination == "S", instance.labour["assembly"],
         data["unload_min"] - forward, -forward),
    ):
        if not active:
            continue
        allowed = [(d * DAY + shift["open_min"] + left,
                    d * DAY + shift["regular_end_min"] + right)
                   for d in range(instance.days)]
        windows = [(max(a, c), min(b, d)) for a, b in windows
                   for c, d in allowed if max(a, c) <= min(b, d)]
    return windows
