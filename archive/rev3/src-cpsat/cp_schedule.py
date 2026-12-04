"""
Re-evaluate a schedule from its event days alone, without the solver.

Every daily profile and cost is recomputed from first principles, so a
modelling or extraction error shows up as a violation or a cost mismatch.
Corresponds to the objectives and constraints of CP-formulation.tex (rev. 3).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from cp_instance import CM3_PER_M3, MICRO, MPD_PER_PD, CPInstance


@dataclass
class Evaluation:
    """Daily profiles (index 0 is day 1), costs in money units, makespan in days."""

    days: np.ndarray
    plates_cut: np.ndarray
    batches: np.ndarray
    lines: np.ndarray
    startups: np.ndarray
    modules_welded: np.ndarray
    welders: np.ndarray
    volume_a: np.ndarray
    trucks_a: np.ndarray
    volume_b: np.ndarray
    trucks_b: np.ndarray
    modules_assembled: np.ndarray
    crew: np.ndarray
    level_factory: np.ndarray
    level_warehouse: np.ndarray
    level_site: np.ndarray
    n_batches: int
    makespan: int
    first_cut: int
    site_span: tuple[int, int]
    costs: dict[str, float]
    f1_micro: int
    violations: list[str]

    @property
    def f1(self) -> float:
        """Total cost in money units."""
        return self.f1_micro / MICRO


def evaluate_schedule(inst: CPInstance, ev: dict[str, list]) -> Evaluation:
    """
    Recompute all profiles, costs and constraint checks.

    Resources are set to the least the event days need, which is what any
    cost-minimising solution uses.

    Parameters
    ----------
    inst : CPInstance
        The scaled instance.
    ev : dict
        ``d_f, d_a, d_b, d_s`` per unit and ``gamma`` per group.

    Returns
    -------
    Evaluation
        Profiles, costs, objectives and violated constraints.
    """
    p = inst.params
    d_f, d_a, d_b, d_s = (np.asarray(ev[k]) for k in ("d_f", "d_a", "d_b", "d_s"))
    gamma = [list(row) for row in ev["gamma"]]
    horizon = int(max(d_s.max(), p.T_max))
    days = np.arange(1, horizon + 1)
    vol = np.asarray(inst.v_mod, dtype=np.int64)
    viol: list[str] = []

    def count(day_list, weights=None) -> np.ndarray:
        out = np.zeros(horizon + 2, dtype=np.int64)
        w = np.ones(len(day_list), dtype=np.int64) if weights is None else weights
        np.add.at(out, np.asarray(day_list, dtype=np.int64), w)
        return out[1 : horizon + 1]

    def ceil_div(x, y):
        return -(-x // y)

    # Precedence and chain
    if np.any(d_a < d_f):
        viol.append("dispatch A before welding")
    if np.any(d_b < d_a + p.L_A):
        viol.append("dispatch B before warehouse arrival")
    if np.any(d_s < d_b + p.L_B):
        viol.append("assembly before site arrival")
    all_cuts = [c for row in gamma for c in row]
    if min(all_cuts) < 1:
        viol.append("cut before day 1")
    for g, (row, members) in enumerate(zip(gamma, inst.consumers)):
        welds = sorted(int(d_f[u]) for u in members)
        if sorted(row) != row:
            viol.append(f"group {g}: plates not sorted")
        if any(c > w for c, w in zip(sorted(row), welds)):
            viol.append(f"group {g}: plate cut after its weld")

    # Site precedence
    members = inst.block_units()
    order = inst.blocks()
    last = {b: max(d_s[u] for u in us) for b, us in members.items()}
    first = {b: min(d_s[u] for u in us) for b, us in members.items()}
    for k in inst.slices:
        for lo, hi in zip(inst.levels, inst.levels[1:]):
            if first[k, hi] < last[k, lo] + p.delta_level:
                viol.append(f"slice {k}: level {hi} starts too early")
    if p.sequential_slices:
        for k1, k2 in zip(inst.slices, inst.slices[1:]):
            if first[k2, inst.levels[0]] < last[k1, inst.levels[-1]] + p.delta_slice:
                viol.append(f"slice {k2} starts before slice {k1} ends")

    # Resources
    plates_cut = count(all_cuts)
    group_days = {(g, c) for g, row in enumerate(gamma) for c in row}
    batches = count([c for _, c in group_days])
    n_batches = int(batches.sum())
    lines = ceil_div(plates_cut, p.kappa)
    startups = np.maximum(np.diff(np.concatenate([[0], lines])), 0)
    welded = count(d_f)
    welders = ceil_div(welded * inst.e_fac, MPD_PER_PD)
    assembled = count(d_s)
    crew = ceil_div(assembled * inst.e_site, MPD_PER_PD)
    volume_a, volume_b = count(d_a, vol), count(d_b, vol)
    trucks_a, trucks_b = ceil_div(volume_a, inst.q_A), ceil_div(volume_b, inst.q_B)
    for label, prof, lim in (
        ("lines", lines, p.L_bar), ("welders", welders, p.W_bar),
        ("crew", crew, p.C_bar), ("trucks A", trucks_a, p.N_bar_A),
        ("trucks B", trucks_b, p.N_bar_B),
    ):
        if prof.max(initial=0) > lim:
            viol.append(f"{label}: {prof.max()} exceeds {lim}")
    if np.any(volume_a < inst.mu_A * trucks_a):
        viol.append("Path A: minimum load violated")
    if np.any(volume_b < inst.mu_B * trucks_b):
        viol.append("Path B: minimum load violated")

    # Stores (end-of-day levels)
    def level(stays) -> np.ndarray:
        diff = np.zeros(horizon + 3, dtype=np.int64)
        for start, end, w in stays:
            diff[start] += w
            diff[end] -= w
        return np.cumsum(diff)[1 : horizon + 1]

    plate_level = np.zeros(horizon, dtype=np.int64)
    for g, (row, cons) in enumerate(zip(gamma, inst.consumers)):
        cut_cum = np.cumsum(count(row))
        used_cum = np.cumsum(count([int(d_f[u]) for u in cons]))
        plate_level += inst.v_pl[g] * (cut_cum - used_cum)
    module_fac = level([(int(d_f[u]), int(d_a[u]), vol[u]) for u in range(len(vol))])
    lev_fac = plate_level + module_fac
    lev_wh = level([(int(d_a[u]) + p.L_A, int(d_b[u]), vol[u]) for u in range(len(vol))])
    lev_st = level([(int(d_b[u]) + p.L_B, int(d_s[u]), vol[u]) for u in range(len(vol))])
    for label, prof, cap in (("factory store", lev_fac, inst.Q_fac),
                             ("warehouse", lev_wh, inst.Q_wh),
                             ("site store", lev_st, inst.Q_st)):
        if prof.max(initial=0) > cap:
            viol.append(f"{label}: {prof.max()} cm3 exceeds {cap}")

    site_start = int((d_b + p.L_B).min())
    makespan = int(d_s.max())
    first_cut = int(min(all_cuts))
    costs_micro = {
        "Production lines": inst.c_L * int(lines.sum()),
        "Line start-ups": inst.c_in * int(startups.sum()),
        "Plate-type switches": inst.c_sw * n_batches,
        "Welders": inst.c_W * int(welders.sum()),
        "Trucks, path A": inst.c_A * int(trucks_a.sum()),
        "Trucks, path B": inst.c_B * int(trucks_b.sum()),
        "Assembly crew": inst.c_C * int(crew.sum()),
        "Crane": inst.c_cr * (makespan - site_start + 1),
        "Holding, factory": inst.h_fac * int(lev_fac.sum()),
        "Holding, warehouse": inst.h_wh * int(lev_wh.sum()),
        "Holding, site": inst.h_st * int(lev_st.sum()),
    }
    return Evaluation(
        days=days, plates_cut=plates_cut, batches=batches, lines=lines,
        startups=startups, modules_welded=welded, welders=welders,
        volume_a=volume_a / CM3_PER_M3, trucks_a=trucks_a,
        volume_b=volume_b / CM3_PER_M3, trucks_b=trucks_b,
        modules_assembled=assembled, crew=crew,
        level_factory=lev_fac / CM3_PER_M3, level_warehouse=lev_wh / CM3_PER_M3,
        level_site=lev_st / CM3_PER_M3, n_batches=n_batches,
        makespan=makespan - first_cut + 1, first_cut=first_cut,
        site_span=(site_start, makespan),
        costs={k: v / MICRO for k, v in costs_micro.items()},
        f1_micro=sum(costs_micro.values()), violations=viol,
    )
