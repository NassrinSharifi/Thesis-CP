"""Verify the one-day assembly scheduler's state across an overnight pause."""

import json
from unittest import TestCase

from src.day_planning.assembly_windows import retime_assembly_windows
from src.day_planning.pilot import FIXTURE, Scenario, daily_plan, instance_for, minute_schedule


class AssemblyWindowTests(TestCase):
    """Keep delivered, partly assembled modules through the midnight boundary."""

    def test_rolls_site_stock_and_completed_placement_forward(self) -> None:
        """A module retains 35 minutes of work and needs no second lift."""
        fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
        instance = instance_for(Scenario(**fixture["scenarios"][0]), fixture)
        candidates, _ = daily_plan(instance, 2)
        seed = minute_schedule(instance, fixture["weld_intervals"], candidates[0])
        before = seed["verification"]
        expected = (before["total_cost_cu"], before["completion_min"],
                    before["first_site_delivery_min"])
        tables, result = retime_assembly_windows(
            instance, seed["tables"], expected, seconds_per_window=1, workers=1, random_seed=0,
        )
        self.assertTrue(result["verification"]["passed"])
        outgoing = result["windows"][0]["outgoing"]
        self.assertEqual(outgoing, result["windows"][1]["incoming"])
        self.assertEqual(outgoing["remaining_effort"], {"B": 35})
        self.assertEqual(outgoing["site_modules"], ["B"])
        self.assertEqual(outgoing["placed_modules"], ["B"])
        self.assertEqual([row["day"] for row in tables["placements"]], [0, 0])
