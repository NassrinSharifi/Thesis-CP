"""Compare daily plans and minute reconstruction with exact small optima."""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest import TestCase

from ortools.sat.python import cp_model as cp

from src.daily import build_daily, event_day, project_schedule
from src.daily_reconstruction import build_reconstruction, build_seed_repair
from src.instance import load_instance
from src.model import _equipment_day_floor, build_model
from src.schedule import extract, verify
from src.work_windows import work_windows


class DailyPlanning(TestCase):
    """Exercise direct delivery, warehouse forwarding and overnight WIP."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load the same verification workbooks as the exact regression suite."""
        root = Path(__file__).resolve().parents[1] / "data"
        parameters = root / "parameters/verification"
        cls.loaded = load_instance(root / "raw/dummy_scale_M2_P4_L2.xlsx",
                                   parameters / "production_assembly.xlsx",
                                   parameters / "transport_storage.xlsx", "sequential")

    def _instance(self, count: int, warehouse: bool = False):
        """Isolate identical modules on separate slices for exact comparison."""
        instance = self.loaded
        modules = [m for m in instance.modules if m.level == 0][:count]
        bom = Counter()
        for module in modules:
            bom.update(instance.bom[module.type])
        routes = deepcopy(instance.routes)
        if warehouse:
            routes["FS"]["trucks"] = 0
        return replace(instance, modules=modules, type_demand=Counter(m.type for m in modules),
                       plate_demand=dict(bom), plate_volume={p: instance.plate_volume[p] for p in bom},
                       routes=routes, days=2)

    def _solver(self) -> cp.CpSolver:
        """Use a deterministic worker and a bounded solve for each comparison."""
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.random_seed = 0
        solver.parameters.max_time_in_seconds = 10
        return solver

    def _verified(self, instance, built, solver: cp.CpSolver) -> tuple[dict, dict]:
        """Extract and independently replay a solved project timetable."""
        tables = extract(instance, built, solver)
        values = [solver.value(v) for v in (built.cost, built.finish, built.parts["first_delivery"])]
        checked = verify(instance, tables, *values)
        self.assertTrue(checked["passed"], checked["errors"])
        return tables, checked

    def test_daily_bounds_and_reconstruction_against_exact(self) -> None:
        """Compare objectives and reconstruct each new plan on one calendar day."""
        for count, warehouse in ((1, True), (2, False)):
            for objective in ("makespan", "cost"):
                with self.subTest(count=count, warehouse=warehouse, objective=objective):
                    instance = self._instance(count, warehouse)
                    metric = "completion_min" if objective == "makespan" else "total_cost_cu"
                    exact = build_model(instance, objective, finish_limit=1080)
                    solver = self._solver()
                    self.assertEqual(solver.solve(exact.model), cp.OPTIMAL)
                    tables, optimum = self._verified(instance, exact, solver)
                    if warehouse and objective == "makespan":
                        self.assertEqual(optimum[metric], 529)
                    master = build_daily(instance, objective, finish_limit=1080)
                    self.assertEqual(solver.solve(master.model), cp.OPTIMAL)
                    bound = int(solver.objective_value)
                    self.assertLessEqual(bound, optimum[metric])
                    plan = {key: solver.value(var) for key, var in master.decisions.items()}
                    minute = build_reconstruction(instance, objective, plan, finish_limit=1080,
                                                  strict=False)
                    self.assertEqual(solver.solve(minute.model), cp.OPTIMAL)
                    _, repaired = self._verified(instance, minute, solver)
                    self.assertEqual(repaired[metric], optimum[metric])
                    projection = project_schedule(instance, tables, optimum["completion_min"])
                    for key, value in projection.items():
                        if value:
                            self.assertIn(key, master.decisions)
                    for key, var in master.decisions.items():
                        master.model.add(var == projection.get(key, 0))
                    self.assertEqual(solver.solve(master.model), cp.OPTIMAL)
                    self.assertEqual(solver.value(master.finish), optimum["completion_min"])
                    self.assertLessEqual(solver.value(master.cost), optimum["total_cost_cu"])

    def test_strict_reconstruction_preserves_overnight_flow(self) -> None:
        """Pass a cross-midnight warehouse arrival and a split assembly through replay."""
        instance = self._instance(1, warehouse=True)
        routes = deepcopy(instance.routes)
        routes["FW"]["travel_min"] = 900
        instance = replace(instance, routes=routes, days=3)
        exact = build_model(instance, "makespan")
        mid = instance.modules[0].id
        for day in (1, 2):
            exact.model.add(exact.parts["work"][mid, "assembly", day]["effort"] == 6)
        exact.model.add(exact.parts["trips"]["FW", 0]["arrival"] == 1440)
        solver = self._solver()
        self.assertEqual(solver.solve(exact.model), cp.OPTIMAL)
        tables, checked = self._verified(instance, exact, solver)
        plan = project_schedule(instance, tables, checked["completion_min"])
        self.assertEqual(event_day(1440), 0)
        self.assertEqual(plan["trips", "FW", 0, 0], 1)
        for checkpoints in ((), (720, 900)):
            with self.subTest(checkpoints=checkpoints):
                master = build_daily(instance, "cost", checkpoints=checkpoints)
                for key, var in master.decisions.items():
                    master.model.add(var == plan.get(key, 0))
                self.assertEqual(solver.solve(master.model), cp.OPTIMAL)
                self.assertLessEqual(solver.value(master.cost), checked["total_cost_cu"])
        minute = build_reconstruction(instance, "makespan", plan)
        self.assertEqual(solver.solve(minute.model), cp.OPTIMAL)
        repaired, replay = self._verified(instance, minute, solver)
        self.assertLessEqual(replay["completion_min"], checked["completion_min"])
        self.assertTrue(any(row["location"] == "S" and row["day"] == 1 and row["volume_vu"]
                            for row in repaired["midnight_stock"]))
        seeded = build_seed_repair(instance, "makespan", tables, checked["completion_min"],
                                   slack_days=1)
        fixed = self._solver()
        fixed.parameters.fix_variables_to_their_hinted_value = True
        self.assertEqual(fixed.solve(seeded.model), cp.OPTIMAL)
        _, replay = self._verified(instance, seeded, fixed)
        self.assertEqual(replay, checked)

    def test_fleet_prefix_bound_prices_empty_return_in_time(self) -> None:
        """One truck and two loads make the second dispatch wait for a return."""
        instance = self._instance(2)
        routes = deepcopy(instance.routes)
        routes["FW"]["trucks"] = routes["WS"]["trucks"] = 0
        routes["FS"].update(trucks=1, return_min=200)
        volume = instance.module_volume[instance.modules[0].type]
        instance = replace(instance, routes=routes, truck_capacity=volume)
        _, old_floor = work_windows(instance)
        _, new_floor = work_windows(instance, placement_ramp=True)
        self.assertGreater(new_floor, old_floor + 100)
        exact = build_model(instance, "makespan")
        solver = self._solver()
        self.assertEqual(solver.solve(exact.model), cp.OPTIMAL)
        _, replay = self._verified(instance, exact, solver)
        self.assertLessEqual(new_floor, replay["completion_min"])

    def test_equipment_floor_accounts_for_the_cost_of_extra_days(self) -> None:
        """A second activation can beat the overtime premium of one long day."""
        shift = [{"open_min": 0, "regular_end_min": 8, "end_min": 12}]
        self.assertEqual(_equipment_day_floor(11, [{"daily": 3, "overtime": 2}], shift), 6)
        self.assertEqual(_equipment_day_floor(11, [{"daily": 8, "overtime": 2}], shift), 14)
