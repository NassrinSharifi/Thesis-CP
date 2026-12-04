"""
CP-SAT model of the gridshell supply chain, revision 3.

Implements formulation/CP-formulation.tex (revision 3) constraint by
constraint; every private builder names the constraints it adds.
"""

from __future__ import annotations

from ortools.sat.python import cp_model as cp

from cp_bounds import BlockChain, block_chain, cost_lower_bound, crew_day_bound
from cp_instance import MPD_PER_PD, CPInstance


class GridshellCP:
    """
    One CP-SAT model of the instance.

    Corresponds to (Obj.1), (Obj.2), the interval variables (I1)-(I4) and
    constraints (CP1)-(CP18) with redundant constraints (R1)-(R5).

    Parameters
    ----------
    instance : CPInstance
        Scaled instance.
    horizon : int or None
        Last admissible day; ``T_max`` if None. In an epsilon-constrained
        solve with makespan bound eps, ``horizon=eps`` is exact (C4 of the
        improvement plan), since the makespan is the last day used.
    anchor : bool
        Add the translation symmetry break "some plate is cut on day 1".
        Valid for every solve (shift invariance), useful for cost solves.
    redundant : bool
        Add the redundant constraints (R1)-(R5).
    """

    model: cp.CpModel

    def __init__(
        self,
        instance: CPInstance,
        horizon: int | None = None,
        anchor: bool = True,
        redundant: bool = True,
    ) -> None:
        self.inst = instance
        self.params = instance.params
        self.model = cp.CpModel()
        self.horizon = horizon or self.params.T_max
        self.chain: BlockChain = block_chain(instance, self.horizon)
        if self.chain.makespan_lb > self.horizon:
            raise ValueError(
                f"horizon {self.horizon} below the makespan bound "
                f"{self.chain.makespan_lb}"
            )
        self.days = list(range(1, self.horizon + 1))
        self.end = self.horizon + 1
        self._add_event_variables()
        self._add_intervals()
        self._add_plates(anchor)
        self._add_stores()
        self._add_daily_resources()
        self._add_trucks()
        self._add_site()
        self._add_symmetry()
        self._define_objectives()
        if redundant:
            self._add_redundant()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def minimize(self, objective: str) -> None:
        """
        Set the objective.

        Parameters
        ----------
        objective : {"F1", "F2"}
            Objective to minimise.
        """
        self.model.minimize({"F1": self.f1, "F2": self.f2}[objective])

    def add_bound(self, f1_ub: int | None = None, f2_ub: int | None = None) -> None:
        """
        Add upper bounds on the objectives (epsilon-constraint).

        Parameters
        ----------
        f1_ub : int or None
            Bound on F1, in micro-units.
        f2_ub : int or None
            Bound on F2, in days.
        """
        if f1_ub is not None:
            self.model.add(self.f1 <= f1_ub)
        if f2_ub is not None:
            self.model.add(self.f2 <= f2_ub)

    def add_hint(self, values: dict[str, int]) -> int:
        """
        Hint a previous solution by variable name.

        Parameters
        ----------
        values : dict of str to int
            Variable values; names absent from this model are ignored, and
            values outside a variable's domain are skipped.

        Returns
        -------
        int
            Number of hinted variables.
        """
        count = 0
        protos = self.model.proto.variables
        for i, var in enumerate(self._all_vars()):
            value = values.get(protos[i].name)
            if value is None:
                continue
            domain = list(protos[i].domain)
            if domain[0] <= value <= domain[-1]:
                self.model.add_hint(var, value)
                count += 1
        return count

    def fix_events(self, events: dict[str, list[int]]) -> None:
        """
        Fix every event day, leaving resources and flags free.

        Parameters
        ----------
        events : dict
            ``d_f, d_a, d_b, d_s`` (per unit) and ``gamma`` (per group, sorted).
        """
        for key in ("d_f", "d_a", "d_b", "d_s"):
            for var, day in zip(getattr(self, key), events[key], strict=True):
                self.model.add(var == day)
        for row, days in zip(self.gamma, events["gamma"], strict=True):
            for var, day in zip(row, days, strict=True):
                self.model.add(var == day)

    def values(self, solver: cp.CpSolver) -> dict[str, int]:
        """Return the value of every variable, by name."""
        protos = self.model.proto.variables
        return {
            protos[i].name: solver.value(v) for i, v in enumerate(self._all_vars())
        }

    def events(self, solver: cp.CpSolver) -> dict[str, list]:
        """Return the event days of the incumbent."""
        out = {k: [solver.value(v) for v in getattr(self, k)]
               for k in ("d_f", "d_a", "d_b", "d_s")}
        out["gamma"] = [[solver.value(v) for v in row] for row in self.gamma]
        return out

    # ------------------------------------------------------------------
    # Variables
    # ------------------------------------------------------------------

    def _all_vars(self) -> list[cp.IntVar]:
        """Every integer variable of the model."""
        get = self.model.get_int_var_from_proto_index
        return [get(i) for i in range(len(self.model.proto.variables))]

    def _add_event_variables(self) -> None:
        """Event days with domains reduced to the block windows (R5)."""
        inst, p, ch = self.inst, self.params, self.chain
        new = self.model.new_int_var
        self.d_f, self.d_a, self.d_b, self.d_s = [], [], [], []
        self.latest_f: list[int] = []
        for u, (_, k) in enumerate(inst.units):
            block = (k, inst.unit_level[u])
            low, high = ch.earliest[block], ch.latest[block]
            up_b = high - p.L_B
            up_a = up_b - p.L_A
            self.d_s.append(new(low, high, f"dS_{u}"))
            self.d_b.append(new(1 + p.L_A, up_b, f"dB_{u}"))
            self.d_a.append(new(1, up_a, f"dA_{u}"))
            self.d_f.append(new(1, up_a, f"dF_{u}"))
            self.latest_f.append(up_a)
        # Plates: D_p order statistics per group (no plate identity).
        self.gamma: list[list[cp.IntVar]] = []
        for g, members in enumerate(inst.consumers):
            latest = sorted(self.latest_f[u] for u in members)
            self.gamma.append(
                [new(1, latest[j], f"g_{g}_{j}") for j in range(len(members))]
            )

    def _add_intervals(self) -> None:
        """(I1)-(I4): every stay in a store is an interval variable."""
        p, model = self.params, self.model
        h = self.horizon
        self.iv_fm, self.iv_wh, self.iv_st, self.iv_kit = [], [], [], []
        for u in range(len(self.inst.units)):
            f, a, b, s = self.d_f[u], self.d_a[u], self.d_b[u], self.d_s[u]
            # (I1) kit of plates not yet consumed: [1, dF)
            self.iv_kit.append(model.new_interval_var(1, f - 1, f, f"ivK_{u}"))
            # (I2) module in the factory store: [dF, dA)
            lam = model.new_int_var(0, h, f"lF_{u}")
            self.iv_fm.append(model.new_interval_var(f, lam, a, f"ivF_{u}"))
            # (I3) warehouse: [dA + L_A, dB)
            lam = model.new_int_var(0, h, f"lW_{u}")
            self.iv_wh.append(
                model.new_interval_var(a + p.L_A, lam, b, f"ivW_{u}")
            )
            # (I4) site store: [dB + L_B, dS)
            lam = model.new_int_var(0, h, f"lS_{u}")
            self.iv_st.append(
                model.new_interval_var(b + p.L_B, lam, s, f"ivS_{u}")
            )

    # ------------------------------------------------------------------
    # Constraints
    # ------------------------------------------------------------------

    def _add_plates(self, anchor: bool) -> None:
        """(CP1)-(CP3): sorted plates, batches, cut-before-weld; anchor (CP17)."""
        model, end = self.model, self.end
        self.batch_flags: list[cp.IntVar] = []
        self.iv_plate_store: list[cp.IntervalVar] = []
        self.plate_store_demand: list[int] = []
        for g, (row, members) in enumerate(zip(self.gamma, self.inst.consumers)):
            for j in range(len(row) - 1):
                model.add(row[j + 1] >= row[j])  # (CP1) sorted
                nu = model.new_bool_var(f"nu_{g}_{j}")
                # (CP2) no new batch => same day as the previous plate
                model.add(row[j + 1] == row[j]).only_enforce_if(nu.Not())
                self.batch_flags.append(nu)
            # (CP3) plates cut by day t >= consumers welded by day t
            intervals, demands = [], []
            for u in members:
                f = self.d_f[u]
                intervals.append(
                    model.new_interval_var(f, end - f, end, f"ivC_{g}_{u}")
                )
                demands.append(1)
            for j, gam in enumerate(row):
                intervals.append(
                    model.new_interval_var(1, gam - 1, gam, f"ivU_{g}_{j}")
                )
                demands.append(1)
                self.iv_plate_store.append(
                    model.new_interval_var(gam, end - gam, end, f"ivP_{g}_{j}")
                )
                self.plate_store_demand.append(self.inst.v_pl[g])
            model.add_cumulative(intervals, demands, len(members))
            for u in members:  # first plate before any consumer
                model.add(row[0] <= self.d_f[u])
        if anchor:  # (CP17) translation symmetry break
            model.add_min_equality(1, [row[0] for row in self.gamma])

    def _add_stores(self) -> None:
        """(CP4)-(CP6): shared factory store, warehouse, site store."""
        inst, model = self.inst, self.model
        # (CP4) plates cut and not yet consumed + finished modules <= Q_fac.
        intervals = self.iv_plate_store + self.iv_kit + self.iv_fm
        demands = self.plate_store_demand + inst.v_kit + inst.v_mod
        model.add_cumulative(intervals, demands, inst.Q_fac + sum(inst.v_kit))
        model.add_cumulative(self.iv_wh, inst.v_mod, inst.Q_wh)  # (CP5)
        model.add_cumulative(self.iv_st, inst.v_mod, inst.Q_st)  # (CP6)

    def _daily(
        self,
        tasks: list[cp.IntervalVar],
        demands: list[int],
        unit: int,
        limit: int,
        name: str,
    ) -> list[cp.IntVar]:
        """One-day tasks against a capacity of ``unit`` per hired unit per day."""
        hired = [self.model.new_int_var(0, limit, f"{name}_{t}") for t in self.days]
        capacity = unit * limit
        intervals, dem = list(tasks), list(demands)
        for t, units in zip(self.days, hired):
            intervals.append(self.model.new_fixed_size_interval_var(t, 1, f"{name}i{t}"))
            dem.append(capacity - unit * units)
        self.model.add_cumulative(intervals, dem, capacity)
        return hired

    def _one_day(self, days: list, name: str) -> list[cp.IntervalVar]:
        """Fixed-size one-day intervals on the given day variables."""
        return [
            self.model.new_fixed_size_interval_var(d, 1, f"{name}{i}")
            for i, d in enumerate(days)
        ]

    def _add_daily_resources(self) -> None:
        """(CP7) lines and start-ups, (CP8) welders, (CP9) crew."""
        inst, p, model = self.inst, self.params, self.model
        plates = [gam for row in self.gamma for gam in row]
        self.lines = self._daily(
            self._one_day(plates, "cut"), [1] * len(plates), p.kappa, p.L_bar, "nL"
        )
        self.startups = []
        previous = 0
        for t, n in zip(self.days, self.lines):
            s = model.new_int_var(0, p.L_bar, f"sL_{t}")
            model.add(s >= n - previous)  # (CP7) idle-to-active increments
            self.startups.append(s)
            previous = n
        n_units = len(inst.units)
        self.welders = self._daily(
            self._one_day(self.d_f, "weld"), [inst.e_fac] * n_units,
            MPD_PER_PD, p.W_bar, "gW",
        )
        self.crew = self._daily(
            self._one_day(self.d_s, "asm"), [inst.e_site] * n_units,
            MPD_PER_PD, p.C_bar, "gC",
        )

    def _path(self, days, q, mu, fleet, name) -> list[cp.IntVar]:
        """(CP10)/(CP12) truck capacity, (CP11)/(CP13) minimum load, no booleans."""
        inst, model, end = self.inst, self.model, self.end
        trucks = self._daily(
            self._one_day(days, f"ship{name}"), inst.v_mod, q, fleet, f"n{name}"
        )
        if mu > 0:
            # Complement intervals: unit u covers every day except its dispatch.
            intervals, demands = [], []
            for u, d in enumerate(days):
                intervals.append(model.new_interval_var(1, d - 1, d, f"pre{name}{u}"))
                intervals.append(
                    model.new_interval_var(d + 1, end - d - 1, end, f"post{name}{u}")
                )
                demands += [inst.v_mod[u], inst.v_mod[u]]
            for t, n in zip(self.days, trucks):
                intervals.append(
                    model.new_fixed_size_interval_var(t, 1, f"min{name}{t}")
                )
                demands.append(mu * n)
            model.add_cumulative(intervals, demands, sum(inst.v_mod))
        return trucks

    def _add_trucks(self) -> None:
        """(CP10)-(CP13) for both paths."""
        inst, p = self.inst, self.params
        self.trucks_a = self._path(self.d_a, inst.q_A, inst.mu_A, p.N_bar_A, "A")
        self.trucks_b = self._path(self.d_b, inst.q_B, inst.mu_B, p.N_bar_B, "B")

    def _add_site(self) -> None:
        """(CP14)-(CP16): block precedence on site, makespan, site start."""
        model, ch = self.model, self.chain
        members = self.inst.block_units()
        self.first, self.last = {}, {}
        for b, units in members.items():
            lo, hi = ch.earliest[b], ch.latest[b]
            self.first[b] = model.new_int_var(lo, hi, f"phi_{b[0]}_{b[1]}")
            self.last[b] = model.new_int_var(lo, hi, f"Gam_{b[0]}_{b[1]}")
            for u in units:
                model.add(self.first[b] <= self.d_s[u])  # (CP14) one-sided
                model.add(self.last[b] >= self.d_s[u])
        for chain in ch.chains:
            for b, nxt in zip(chain, chain[1:]):
                model.add(self.first[nxt] >= self.last[b] + ch.gap_after[b])  # (CP15)
        if not self.params.sequential_slices:
            tops = [(k, self.inst.levels[-1]) for k in self.inst.slices]
            for x, y in zip(tops, tops[1:]):
                model.add(self.last[x] <= self.last[y])  # slice labelling
        self.makespan = model.new_int_var(ch.makespan_lb, self.horizon, "T_end")
        for b in members:
            model.add(self.makespan >= self.last[b])  # (CP16)
        self.site_start = model.new_int_var(1, self.horizon, "S_site")
        for u, d in enumerate(self.d_b):
            model.add(self.site_start <= d + self.params.L_B)  # (CP16) one-sided

    def _add_symmetry(self) -> None:
        """(CP18) FIFO between the copies of one module type (sequential slices)."""
        if not self.params.sequential_slices:
            return
        by_type: dict[int, list[int]] = {}
        for u, (m, _) in enumerate(self.inst.units):
            by_type.setdefault(m, []).append(u)
        for units in by_type.values():
            for x, y in zip(units, units[1:]):
                for key in ("d_f", "d_a", "d_b"):
                    seq = getattr(self, key)
                    self.model.add(seq[x] <= seq[y])

    def _add_redundant(self) -> None:
        """(R1)-(R4): aggregate counting rows and block span rows."""
        inst, p, model, ch = self.inst, self.params, self.model, self.chain
        lb = cost_lower_bound(inst, ch)
        n = len(inst.units)
        volume = sum(inst.v_mod)
        model.add(sum(self.lines) * p.kappa >= inst.n_plates)  # (R1)
        model.add(sum(self.welders) * MPD_PER_PD >= n * inst.e_fac)
        model.add(sum(self.crew) >= crew_day_bound(inst, ch))
        model.add(sum(self.trucks_a) * inst.q_A >= volume)
        model.add(sum(self.trucks_b) * inst.q_B >= volume)
        model.add(sum(self.startups) >= 1)
        for b in self.first:  # (R2) block spans
            model.add(self.last[b] >= self.first[b] + ch.duration[b] - 1)
        for chain in ch.chains:  # (R3) site start before the first block
            model.add(self.first[chain[0]] >= self.site_start)
        model.add(self.makespan - self.site_start + 1 >= ch.site_span_lb)
        model.add(self.f1 >= lb["total"])  # (R4) objective bound

    # ------------------------------------------------------------------
    # Objectives
    # ------------------------------------------------------------------

    def _define_objectives(self) -> None:
        """Build (Obj.1) total cost and (Obj.2) makespan."""
        inst, p = self.inst, self.params
        terms = []
        terms.append(inst.c_L * sum(self.lines))
        terms.append(inst.c_in * sum(self.startups))
        terms.append(inst.c_sw * (len(self.gamma) + sum(self.batch_flags)))
        terms.append(inst.c_W * sum(self.welders))
        terms.append(inst.c_A * sum(self.trucks_a))
        terms.append(inst.c_B * sum(self.trucks_b))
        terms.append(inst.c_C * sum(self.crew))
        terms.append(inst.c_cr * (self.makespan - self.site_start + 1))
        hold_fac = []
        for g, row in enumerate(self.gamma):
            hold_fac.append(-inst.v_pl[g] * sum(row))
        for u in range(len(inst.units)):
            hold_fac.append(inst.v_kit[u] * self.d_f[u])
            hold_fac.append(inst.v_mod[u] * (self.d_a[u] - self.d_f[u]))
        terms.append(inst.h_fac * sum(hold_fac))
        wh = sum(
            inst.v_mod[u] * (self.d_b[u] - self.d_a[u] - p.L_A)
            for u in range(len(inst.units))
        )
        st = sum(
            inst.v_mod[u] * (self.d_s[u] - self.d_b[u] - p.L_B)
            for u in range(len(inst.units))
        )
        terms.append(inst.h_wh * wh)
        terms.append(inst.h_st * st)
        self.f1 = sum(terms)
        self.f2 = self.makespan
