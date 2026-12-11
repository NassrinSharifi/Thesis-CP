"""Verify the exact tail model and its empty-boundary precondition."""

import json
from unittest import TestCase

from ortools.sat.python import cp_model as cp

from src.day_planning.deadline import _combine, build_tail
from src.day_planning.pilot import FIXTURE, Scenario, daily_plan, instance_for, minute_schedule
from src.schedule import extract, verify


class DeadlineTailTests(TestCase):
    """Use small instances with known punctual and overnight schedules."""

    def test_tail_replays_an_executable_one_day_schedule(self) -> None:
        """Check kit matching, trip occupancy, assembly and complete replay."""
        instance, tables = self._pilot(2, 1)
        local, built = build_tail(instance, tables, prefix_days=0, deadline_days=1)
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.max_time_in_seconds = 3
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        full = _combine(tables, extract(local, built, solver), 0, instance)
        finish = solver.value(built.finish)
        delivery = solver.value(built.parts["first_delivery"])
        cost = verify(instance, full, None, finish, delivery)["total_cost_cu"]
        replay = verify(instance, full, cost, finish, delivery)
        self.assertTrue(replay["passed"], replay["errors"])

    def test_tail_rejects_site_carryover_at_its_boundary(self) -> None:
        """The empty-state neighborhood must reject unfinished stocked work."""
        instance, tables = self._pilot(0, 2)
        with self.assertRaisesRegex(ValueError, "outstanding material inventory"):
            build_tail(instance, tables, prefix_days=1, deadline_days=2)

    @staticmethod
    def _pilot(scenario_index: int, day: int) -> tuple:
        """Return one verified synthetic seed for the requested finish day."""
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        scenario = Scenario(**fixture["scenarios"][scenario_index])
        instance = instance_for(scenario, fixture)
        candidates, _ = daily_plan(instance, day)
        witness = minute_schedule(instance, fixture["weld_intervals"], candidates[0])
        return instance, witness["tables"]
