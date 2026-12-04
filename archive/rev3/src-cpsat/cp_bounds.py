"""
Instance-derived bounds: site block chain, time windows, objective bounds.

Corresponds to "Derived quantities" and the redundant constraints (R1)-(R4)
of formulation/CP-formulation.tex (revision 3). Everything here is computed
from the parameters; nothing is hardcoded.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from cp_instance import MPD_PER_PD, CPInstance


@dataclass(frozen=True)
class BlockChain:
    """
    Site blocks (slice, level) with minimum durations and time windows.

    ``chains`` holds one ordered list of blocks per independent chain: one
    chain in total for sequential slices, one per slice otherwise. ``gap_after``
    is the minimum gap from the last day of a block to the first day of the
    next block in its chain. ``earliest[b]`` is the earliest first day and
    ``latest[b]`` the latest last day of block ``b`` for horizon ``horizon``.
    """

    horizon: int
    first_site_day: int
    duration: dict[tuple[int, int], int]
    chains: list[list[tuple[int, int]]]
    gap_after: dict[tuple[int, int], int]
    earliest: dict[tuple[int, int], int]
    latest: dict[tuple[int, int], int]
    makespan_lb: int
    site_span_lb: int


def block_chain(inst: CPInstance, horizon: int) -> BlockChain:
    """
    Compute block durations, gaps, windows and the makespan lower bound.

    Parameters
    ----------
    inst : CPInstance
        The instance.
    horizon : int
        Last admissible day.

    Returns
    -------
    BlockChain
        Durations, chains, windows and bounds.
    """
    p = inst.params
    members = inst.block_units()
    cap = inst.site_cap
    duration = {b: math.ceil(len(us) / cap) for b, us in members.items()}
    per_slice = [[(k, lv) for lv in inst.levels] for k in inst.slices]
    gap_after: dict[tuple[int, int], int] = {}
    for chain in per_slice:
        for b in chain[:-1]:
            gap_after[b] = p.delta_level
    if p.sequential_slices:
        chains = [[b for chain in per_slice for b in chain]]
        for chain, nxt in zip(per_slice, per_slice[1:]):
            gap_after[chain[-1]] = p.delta_slice
    else:
        chains = per_slice
    first = 1 + p.L_A + p.L_B
    earliest: dict[tuple[int, int], int] = {}
    latest: dict[tuple[int, int], int] = {}
    span_lb = 0
    for chain in chains:
        day = first
        for b in chain:
            earliest[b] = day
            day += duration[b] - 1 + gap_after.get(b, 0)
        span_lb = max(span_lb, day - first + 1)
        day = horizon
        for b in reversed(chain):
            latest[b] = day
            prev = chain[chain.index(b) - 1] if chain.index(b) > 0 else None
            if prev is not None:
                day -= duration[b] - 1 + gap_after[prev]
    total_days = math.ceil(len(inst.units) / cap)
    span_lb = max(span_lb, total_days)
    return BlockChain(
        horizon=horizon,
        first_site_day=first,
        duration=duration,
        chains=chains,
        gap_after=gap_after,
        earliest=earliest,
        latest=latest,
        makespan_lb=first + span_lb - 1,
        site_span_lb=span_lb,
    )


def cost_lower_bound(inst: CPInstance, chain: BlockChain) -> dict[str, int]:
    """
    Aggregate lower bound on every cost term, in micro-units.

    Each term is a counting argument: total work divided by the most one
    resource unit can do, rounded up (R1 in the formulation).

    Parameters
    ----------
    inst : CPInstance
        The instance.
    chain : BlockChain
        Site chain, for the crane term.

    Returns
    -------
    dict of str to int
        Bound per cost term and ``"total"``.
    """
    p = inst.params
    n = len(inst.units)
    volume = sum(inst.v_mod)
    bound = {
        "lines": inst.c_L * math.ceil(inst.n_plates / p.kappa),
        "line start-ups": inst.c_in * 1,
        "switches": inst.c_sw * len(inst.group_ids),
        "welders": inst.c_W * math.ceil(n * inst.e_fac / MPD_PER_PD),
        "trucks A": inst.c_A * math.ceil(volume / inst.q_A),
        "trucks B": inst.c_B * math.ceil(volume / inst.q_B),
        "crew": inst.c_C * crew_day_bound(inst, chain),
        "crane": inst.c_cr * chain.site_span_lb,
        "holding": 0,
    }
    bound["total"] = sum(bound.values())
    return bound


def crew_day_bound(inst: CPInstance, chain: BlockChain) -> int:
    """
    Least number of paid crew-days.

    Blocks of one chain never share a day when every gap is at least one day,
    so the per-day rounding applies block by block (R1b in the formulation).
    """
    total = math.ceil(len(inst.units) * inst.e_site / MPD_PER_PD)
    members = inst.block_units()
    best = total
    for blocks in chain.chains:
        if all(chain.gap_after.get(b, 1) >= 1 for b in blocks):
            per_block = sum(
                math.ceil(len(members[b]) * inst.e_site / MPD_PER_PD)
                for b in blocks
            )
            best = max(best, per_block)
    return best
