"""
Constructive schedule used as the warm start (hint) of every solve.

Site-first list scheduling: blocks are assembled at full crew capacity, then
each earlier stage is placed backwards with its own capacity, and plates are
cut in as few campaigns as the lines and the store allow. Every candidate is
checked by ``evaluate_schedule``; only a violation-free one is returned.
Corresponds to "Warm start" in the Solution Protocol of CP-formulation.tex.
"""

from __future__ import annotations

from cp_bounds import block_chain
from cp_instance import CPInstance
from cp_schedule import Evaluation, evaluate_schedule


def greedy_schedule(
    inst: CPInstance, max_offset: int = 30, prefer: str = "cost", extra: int = 3
) -> tuple[dict[str, list], Evaluation] | None:
    """
    Build the best violation-free constructive schedule found.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    max_offset : int, optional
        Largest delay of the site start tried, in days.
    prefer : {"cost", "makespan"}
        Rank candidates by cost, or by makespan and then cost.
    extra : int, optional
        Offsets tried after the first one that gives a schedule.

    Returns
    -------
    tuple or None
        Event days and their evaluation, or None if every variant violates
        a constraint.
    """
    policies = [("campaign", 0)] + [
        ("single", n) for n in range(1, inst.params.L_bar + 1)
    ]
    found: list[tuple[dict, Evaluation]] = []
    first_ok = None
    for offset in range(max_offset + 1):
        if first_ok is not None and offset > first_ok + extra:
            break
        for mode in ("eager", 1.0, 0.75, 0.5, 0.0):
            for order in ("volume", "data", "volume_balanced", "data_balanced"):
                for policy in policies:
                    events = _construct(inst, offset, mode, order, policy)
                    if events is None:
                        continue
                    ev = evaluate_schedule(inst, events)
                    if ev.violations:
                        continue
                    found.append((events, ev))
                    if first_ok is None:
                        first_ok = offset
    if not found:
        return None
    if prefer == "makespan":
        return min(found, key=lambda x: (x[1].makespan, x[1].f1_micro))
    return min(found, key=lambda x: x[1].f1_micro)


def _construct(inst: CPInstance, offset: int, fill: float, order: str,
               policy: tuple[str, int] = ("campaign", 0)):
    """One constructive pass; None if an event falls before day 1."""
    p = inst.params
    chain = block_chain(inst, p.T_max)
    members = inst.block_units()
    n = len(inst.units)
    d_s = [0] * n
    day = chain.first_site_day + offset
    sequence: list[int] = []
    balanced = order.endswith("balanced")
    for blocks in [[b for c in chain.chains for b in c]]:
        prev = None
        for b in blocks:
            if prev is not None:
                day += chain.gap_after.get(prev, p.delta_level)
            units = members[b]
            if order.startswith("volume"):
                units = sorted(units, key=lambda u: -inst.v_mod[u])
            span = chain.duration[b]
            for i, u in enumerate(units):
                if balanced:
                    d_s[u] = day + i * span // len(units)
                else:
                    d_s[u] = day + i // inst.site_cap
                sequence.append(u)
            day = max(d_s[u] for u in units)
            prev = b
    if max(d_s) > p.T_max:
        return None
    if fill == "eager":
        return _construct_eager(inst, sequence, d_s, policy)
    d_b = _ship(inst, sequence, [d - p.L_B for d in d_s],
                inst.q_B, p.N_bar_B, fill, 1 + p.L_A)
    if d_b is None:
        return None
    seq_b = sorted(range(n), key=lambda u: (d_b[u], d_s[u]))
    d_a = _ship(inst, seq_b, [d - p.L_A for d in d_b],
                inst.q_A, p.N_bar_A, fill, 1)
    if d_a is None:
        return None
    d_f = _weld(inst, d_a)
    if d_f is None:
        return None
    if policy[0] == "campaign":
        gamma = _cut(inst, d_f)
    else:
        gamma = _cut_single(inst, d_f, policy[1])
    if gamma is None:
        return None
    return {"d_f": d_f, "d_a": d_a, "d_b": d_b, "d_s": d_s, "gamma": gamma}


def _ship(inst, sequence, due, q, fleet, fill, earliest):
    """
    Group units into daily loads, each leaving by the due day of its first unit.

    ``fill`` is the share of the daily truck capacity a load may use; 0 means
    just in time: one load per due day, with a load below the minimum load
    merged into the previous one (shipped earlier).
    """
    if fill == 0.0:
        return _ship_daily(inst, sequence, due, q, fleet, earliest)
    cap = int(q * fleet * fill)
    loads: list[list[int]] = []
    volume = 0
    for u in sequence:
        if loads and volume + inst.v_mod[u] <= cap:
            loads[-1].append(u)
            volume += inst.v_mod[u]
        else:
            loads.append([u])
            volume = inst.v_mod[u]
    out = [0] * len(inst.units)
    used: set[int] = set()
    for load in reversed(loads):
        day = min(due[u] for u in load)
        while day in used:
            day -= 1
        if day < earliest:
            return None
        used.add(day)
        for u in load:
            out[u] = day
    return out


def _ship_daily(inst, sequence, due, q, fleet, earliest):
    """Just-in-time loads per due day; small loads merged into the previous."""
    mu = inst.mu_A if q == inst.q_A else inst.mu_B
    by_day: dict[int, list[int]] = {}
    for u in sequence:
        by_day.setdefault(due[u], []).append(u)
    days = sorted(by_day)
    loads = [[d, list(by_day[d])] for d in days]
    merged: list[list] = []
    for day, units in loads:
        vol = sum(inst.v_mod[u] for u in units)
        trucks = -(-vol // q)
        if merged and vol < mu * trucks:
            prev = merged[-1]
            total = vol + sum(inst.v_mod[u] for u in prev[1])
            if total <= q * fleet:
                prev[1].extend(units)
                continue
        merged.append([day, units])
    out = [0] * len(inst.units)
    for day, units in merged:
        if day < earliest:
            return None
        for u in units:
            out[u] = day
    return out


def _weld(inst, d_a):
    """Weld each unit as late as possible before its dispatch."""
    load: dict[int, int] = {}
    out = [0] * len(inst.units)
    for u in sorted(range(len(d_a)), key=lambda u: -d_a[u]):
        day = d_a[u]
        while load.get(day, 0) >= inst.weld_cap:
            day -= 1
        if day < 1:
            return None
        load[day] = load.get(day, 0) + 1
        out[u] = day
    return out


def _cut(inst, d_f):
    """Cut plates in campaigns: on the day the earliest uncut need falls due."""
    p = inst.params
    needs = sorted(
        (d_f[u], g) for g, cons in enumerate(inst.consumers) for u in cons
    )
    per_day = p.kappa * p.L_bar
    cut: list[list[int]] = [[] for _ in inst.consumers]
    i = 0
    while i < len(needs):
        day = needs[i][0]
        held = 0
        count = 0
        while i < len(needs) and count < per_day:
            weld_day, g = needs[i]
            if weld_day > day and held + inst.v_pl[g] > inst.Q_fac // 4:
                break
            if weld_day > day:
                held += inst.v_pl[g]
            cut[g].append(day)
            count += 1
            i += 1
    return [sorted(row) for row in cut]


def _cut_single(inst, d_f, lines):
    """
    Cut every group in one batch, on consecutive days from day 1.

    Groups are taken in order of their first need, ``lines`` lines run every
    day until all plates are cut. Returns None if a group cannot be cut by
    the day it is first needed.
    """
    capacity = inst.params.kappa * lines
    first_need = [min(d_f[u] for u in cons) for cons in inst.consumers]
    order = sorted(range(len(inst.consumers)), key=lambda g: first_need[g])
    day, used = 1, 0
    gamma: list[list[int]] = [[] for _ in inst.consumers]
    for g in order:
        size = len(inst.consumers[g])
        if size > capacity:
            return None
        if used + size > capacity:
            day, used = day + 1, 0
        if day > first_need[g]:
            return None
        gamma[g] = [day] * size
        used += size
    return gamma


def _construct_eager(inst, sequence, d_s, policy):
    """
    Forward construction: weld at full rate from day 1 in site order, ship
    Path A once a minimum load is waiting or a unit falls due, Path B just
    in time.
    """
    p = inst.params
    n = len(inst.units)
    d_f = [0] * n
    for i, u in enumerate(sequence):
        d_f[u] = 1 + i // inst.weld_cap
    due_a = {u: d_s[u] - p.L_B - p.L_A for u in range(n)}
    d_a = _forward_ship(inst, sequence, d_f, due_a, inst.q_A, inst.mu_A, p.N_bar_A)
    if d_a is None:
        return None
    ready_b = [d + p.L_A for d in d_a]
    # Path B just in time (the site store is the small one), checked for
    # readiness at the warehouse.
    d_b = _ship_daily(inst, sequence, [d - p.L_B for d in d_s], inst.q_B,
                      p.N_bar_B, 1 + p.L_A)
    if d_b is None or any(b < r for b, r in zip(d_b, ready_b)):
        return None
    if policy[0] == "campaign":
        gamma = _cut(inst, d_f)
    else:
        gamma = _cut_single(inst, d_f, policy[1])
    if gamma is None:
        return None
    return {"d_f": d_f, "d_a": d_a, "d_b": d_b, "d_s": d_s, "gamma": gamma}


def _forward_ship(inst, sequence, ready, due, q, mu, fleet):
    """Day by day: ship waiting units once they make a full-enough load."""
    out = [0] * len(inst.units)
    waiting: list[int] = []
    pending = sorted(sequence, key=lambda u: (ready[u], due[u]))
    i = 0
    last = max(due.values())
    for day in range(1, last + 1):
        while i < len(pending) and ready[pending[i]] <= day:
            waiting.append(pending[i])
            i += 1
        if not waiting:
            continue
        waiting.sort(key=lambda u: due[u])
        load, vol = [], 0
        for u in waiting:
            if vol + inst.v_mod[u] > q * fleet:
                break
            load.append(u)
            vol += inst.v_mod[u]
        forced = any(due[u] <= day for u in waiting)
        if forced and any(due[u] <= day for u in waiting[len(load):]):
            return None
        trucks = -(-vol // q)
        if vol >= mu * trucks or forced:
            for u in load:
                out[u] = day
            waiting = waiting[len(load):]
    if waiting or i < len(pending):
        return None
    return out
