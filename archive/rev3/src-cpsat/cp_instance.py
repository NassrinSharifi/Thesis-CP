"""
Manual parameters and the integer-scaled instance for the CP-SAT model.

Corresponds to "Unit System", "Sets and Indices" and "Parameters" in
formulation/CP-formulation.tex (revision 3).
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass, fields, replace
from pathlib import Path

from src.data_loader import StructureData, load_structure_data

CM3_PER_M3 = 1_000_000
"""Cubic centimetres per cubic metre."""

MICRO = 1_000_000
"""Micro-units of money per unit of money."""

MPD_PER_PD = 1_000
"""Milli-person-days per person-day."""

_TOLERANCE = 1e-6
"""Absorbs floating-point noise when testing or rounding a scaled value."""


@dataclass(frozen=True)
class CPParameters:
    """
    Manually set parameters, in source units (m3, money, person-days).

    Corresponds to the Parameters table of CP-formulation.tex, revision 3.
    """

    kappa: int
    L_bar: int
    Q_fac: float
    e_fac: float
    W_bar: int
    q_A: float
    mu_A: float
    N_bar_A: int
    L_A: int
    q_B: float
    mu_B: float
    N_bar_B: int
    L_B: int
    Q_wh: float
    Q_st: float
    e_site: float
    C_bar: int
    delta_level: int
    delta_slice: int
    sequential_slices: bool
    c_L: float
    c_in: float
    c_sw: float
    c_W: float
    c_A: float
    c_B: float
    c_C: float
    c_cr: float
    h_fac: float
    h_wh: float
    h_st: float
    T_max: int


@dataclass(frozen=True)
class CPInstance:
    """
    Integer data consumed by the model builder.

    Volumes in cm3 (rounded up), money in micro-units, effort in
    milli-person-days. A *unit* ``u`` is the module of type ``m`` destined
    for slice ``k``; ``units[u] = (m, k)``. Plates carry no identity: group
    ``p`` has ``D[p]`` interchangeable plates consumed by ``consumers[p]``.
    """

    name: str
    params: CPParameters
    module_ids: list[str]
    group_ids: list[str]
    slices: list[int]
    levels: list[int]
    units: list[tuple[int, int]]
    unit_level: list[int]
    unit_groups: list[list[int]]
    consumers: list[list[int]]
    v_mod: list[int]
    v_pl: list[int]
    v_kit: list[int]
    Q_fac: int
    Q_wh: int
    Q_st: int
    q_A: int
    q_B: int
    mu_A: int
    mu_B: int
    e_fac: int
    e_site: int
    c_L: int
    c_in: int
    c_sw: int
    c_W: int
    c_A: int
    c_B: int
    c_C: int
    c_cr: int
    h_fac: int
    h_wh: int
    h_st: int
    load_seconds: float = 0.0

    @property
    def D(self) -> list[int]:
        """Plates of each group in the whole structure."""
        return [len(c) for c in self.consumers]

    @property
    def n_plates(self) -> int:
        """Total number of plates."""
        return sum(self.D)

    @property
    def weld_cap(self) -> int:
        """Most modules that can be welded on one day."""
        return MPD_PER_PD * self.params.W_bar // self.e_fac

    @property
    def site_cap(self) -> int:
        """Most modules that can be assembled on one day."""
        return MPD_PER_PD * self.params.C_bar // self.e_site

    def blocks(self) -> list[tuple[int, int]]:
        """Site blocks (slice, level) in assembly order for sequential slices."""
        return [(k, lv) for k in self.slices for lv in self.levels]

    def block_units(self) -> dict[tuple[int, int], list[int]]:
        """Units of each block."""
        out: dict[tuple[int, int], list[int]] = {b: [] for b in self.blocks()}
        for u, (_, k) in enumerate(self.units):
            out[k, self.unit_level[u]].append(u)
        return out


def load_parameters(path: str | Path, scenario: str) -> CPParameters:
    """
    Read one named scenario from the manual parameter file.

    Parameters
    ----------
    path : str or Path
        JSON file holding the scenarios (data/cp_parameters.json).
    scenario : str
        Scenario key, e.g. ``"dummy"`` or ``"case_study"``.

    Returns
    -------
    CPParameters
        The parameters exactly as written in the file.

    Raises
    ------
    KeyError
        If the scenario is missing, or has absent or unknown fields.
    """
    table = json.loads(Path(path).read_text(encoding="utf-8"))
    if scenario not in table:
        raise KeyError(f"Scenario '{scenario}' not found in {path}")
    entry = table[scenario]
    expected = {f.name for f in fields(CPParameters)}
    if set(entry) != expected:
        raise KeyError(
            f"Scenario '{scenario}': missing {sorted(expected - set(entry))}, "
            f"unknown {sorted(set(entry) - expected)}"
        )
    return CPParameters(**entry)


def build_instance(
    data_path: str | Path,
    params: CPParameters,
    theta_mm: float = 7.5,
) -> CPInstance:
    """
    Load a structure file and convert everything to integers.

    Parameters
    ----------
    data_path : str or Path
        Structure workbook (dummy or real).
    params : CPParameters
        Manual parameters.
    theta_mm : float, optional
        Plate thickness in mm.

    Returns
    -------
    CPInstance
        The scaled instance.

    Raises
    ------
    ValueError
        If a parameter is not integral in its unit, or the instance is
        infeasible by inspection.
    """
    start = time.perf_counter()
    sd = load_structure_data(data_path, theta_mm=theta_mm)
    instance = _scale(Path(data_path).stem, sd, params)
    return replace(instance, load_seconds=time.perf_counter() - start)


def _scale(name: str, sd: StructureData, p: CPParameters) -> CPInstance:
    """Convert parsed data and parameters into a CPInstance."""
    module_index = {m: i for i, m in enumerate(sd.module_ids)}
    group_index = {g: i for i, g in enumerate(sd.group_ids)}
    slices = list(range(1, sd.n_m + 1))
    units = [(i, k) for k in slices for i in range(len(sd.module_ids))]
    unit_of = {pair: u for u, pair in enumerate(units)}
    unit_level = [sd.level_of_module[sd.module_ids[i]] for i, _ in units]

    unit_groups: list[list[int]] = [[] for _ in units]
    consumers: list[list[int]] = [[] for _ in sd.group_ids]
    for (module, group), used in sorted(sd.a_mp.items()):
        if not used:
            continue
        for k in slices:
            u = unit_of[(module_index[module], k)]
            unit_groups[u].append(group_index[group])
            consumers[group_index[group]].append(u)

    v_mod = [_up(sd.v_mod_m3[sd.module_ids[m]] * CM3_PER_M3) for m, _ in units]
    v_pl = [_up(sd.v_pl_m3[g] * CM3_PER_M3) for g in sd.group_ids]
    v_kit = [sum(v_pl[g] for g in groups) for groups in unit_groups]

    money = {
        key: _exact(getattr(p, key) * MICRO, key)
        for key in ("c_L", "c_in", "c_sw", "c_W", "c_A", "c_B", "c_C", "c_cr")
    }
    instance = CPInstance(
        name=name,
        params=p,
        module_ids=list(sd.module_ids),
        group_ids=list(sd.group_ids),
        slices=slices,
        levels=list(sd.levels),
        units=units,
        unit_level=unit_level,
        unit_groups=unit_groups,
        consumers=consumers,
        v_mod=v_mod,
        v_pl=v_pl,
        v_kit=v_kit,
        Q_fac=_up(p.Q_fac * CM3_PER_M3),
        Q_wh=_up(p.Q_wh * CM3_PER_M3),
        Q_st=_up(p.Q_st * CM3_PER_M3),
        q_A=_up(p.q_A * CM3_PER_M3),
        q_B=_up(p.q_B * CM3_PER_M3),
        mu_A=_up(p.mu_A * CM3_PER_M3),
        mu_B=_up(p.mu_B * CM3_PER_M3),
        e_fac=_exact(p.e_fac * MPD_PER_PD, "e_fac"),
        e_site=_exact(p.e_site * MPD_PER_PD, "e_site"),
        h_fac=_exact(p.h_fac, "h_fac"),
        h_wh=_exact(p.h_wh, "h_wh"),
        h_st=_exact(p.h_st, "h_st"),
        **money,
    )
    _check(instance)
    return instance


def _up(value: float) -> int:
    """Round up, ignoring floating-point noise."""
    return math.ceil(value - _TOLERANCE)


def _exact(value: float, label: str) -> int:
    """Return an integer that must equal ``value`` in its scaled unit."""
    rounded = round(value)
    if abs(value - rounded) > _TOLERANCE:
        raise ValueError(f"{label} is not integral in its unit: {value}")
    return rounded


def _check(inst: CPInstance) -> None:
    """Reject single items that cannot fit any daily capacity."""
    p = inst.params
    problems: list[str] = []
    if inst.weld_cap < 1:
        problems.append("one module exceeds a full day of all welders")
    if inst.site_cap < 1:
        problems.append("one module exceeds a full day of the whole crew")
    largest = max(inst.v_mod)
    if largest > inst.q_A * p.N_bar_A or largest > inst.q_B * p.N_bar_B:
        problems.append("the largest module exceeds a day of truck capacity")
    if problems:
        raise ValueError("; ".join(problems))
