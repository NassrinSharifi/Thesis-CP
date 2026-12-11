"""Regression cases for minute-level handoffs and saved-run diagnostics."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from openpyxl import load_workbook
from ortools.sat.python import cp_model as cp

from src.case_test import plan_case_test
from src.instance import load_instance
from src.inventory import _later_midnights
from src.model import build_assembly_relaxation, build_model
from src.neighborhood import restrict_to_tail
from src.results import write_json, write_tables
from src.schedule import extract, verify
from src.solve import RunSettings, run
from src.warm_start import install_warm_start
from src.work_windows import WorkCalendar, group_work_minutes, work_windows


ROOT = Path(__file__).resolve().parents[1]
STRUCTURE = Path("data/raw/dummy_scale_M2_P4_L2.xlsx")
PARAMETERS = Path("data/parameters/verification")
PRODUCTION = PARAMETERS / "production_assembly.xlsx"
LOGISTICS = PARAMETERS / "transport_storage.xlsx"
NOTEBOOK = Path("notebooks/01_model_verification.ipynb")


class ModelVerification(TestCase):
    """Use one module from the workbook to isolate inventory and route rules."""

    @classmethod
    def setUpClass(cls) -> None:
        """Load the same verification inputs used in the notebook."""
        loaded = load_instance(ROOT / STRUCTURE, ROOT / PRODUCTION, ROOT / LOGISTICS,
                               "parallel")
        module = next(module for module in loaded.modules if module.level == 0)
        plates = loaded.bom[module.type]
        cls.instance = replace(
            loaded, modules=[module], plate_demand=plates, type_demand={module.type: 1},
            plate_volume={plate: loaded.plate_volume[plate] for plate in plates},
            bom={module.type: plates}, module_volume={module.type: loaded.module_volume[module.type]},
        )

    def test_warehouse_handoff_and_replay(self) -> None:
        """A single-module load may forward at its unloading completion (C7, C10)."""
        routes = deepcopy(self.instance.routes)
        routes["FS"]["trucks"] = 0
        instance = replace(self.instance, routes=routes)
        built = build_model(instance, "makespan")
        upstream = built.parts["trips"]["FW", 0]
        downstream = built.parts["trips"]["WS", 0]
        built.model.add(upstream["arrival"] == downstream["start"])
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 10
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        tables = extract(instance, built, solver)
        self.assertEqual({row["route"] for row in tables["trips"]}, {"FW", "WS"})
        values = [solver.value(key) for key in
                  (built.cost, built.finish, built.parts["first_delivery"])]
        result = verify(instance, tables, *values)
        self.assertTrue(result["passed"], result["errors"])
        # 480 opening + 13 cutting/setup + 6 welding + 24 trips + 6 assembly.
        self.assertEqual(result["completion_min"], 529)
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            write_json(folder / "summary.json", result)
            write_tables(folder / "tables", tables)
            replay = build_model(instance, "makespan")
            seed = install_warm_start(replay, instance, folder, 10, folder / "hint.log")
            self.assertTrue(seed["verified"])
            self.assertEqual(seed["completion_min"], 529)
            self.assertEqual(seed["hinted_variables"], len(replay.model.proto.variables))
            neighborhood = restrict_to_tail(replay, instance, 1, 0)
            self.assertEqual(neighborhood["movable_trips"], 2)
            self.assertEqual(replay.model.validate(), "")
            self.assertEqual(solver.solve(replay.model), cp.OPTIMAL)
            self.assertLessEqual(solver.value(replay.finish), 529)
        tables["cargo"][1]["quantity"] += 1
        result = verify(instance, tables, *values)
        self.assertFalse(result["passed"])
        self.assertTrue(any("balance" in error for error in result["errors"]))

    def test_loader_accepts_mixed_crane_needs_at_one_level(self) -> None:
        """A low level may need a crane only for its large modules."""
        parameters = ROOT / "data/parameters"
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "mixed_placement.xlsx"
            workbook = load_workbook(parameters / "production_assembly.xlsx")
            for level, band, _, placement in workbook["Assembly"].iter_rows(min_row=2):
                if level.value == 2:
                    placement.value = 12 if band.value == "large" else 0
            workbook.save(path)
            workbook.close()
            inst = load_instance(ROOT / "data/raw/Structure-Data-v1.xlsx", path,
                                 parameters / "transport_storage.xlsx", "sequential")
        level_two = [m for m in inst.modules if m.level == 2]
        self.assertEqual({inst.assembly_at(m)["placement"] for m in level_two}, {0, 12})
        self.assertTrue(all(inst.assembly_at(m)["placement"] == (12 if m.band == "large" else 0)
                            for m in level_two))

    def test_work_windows_follow_the_slice_policy(self) -> None:
        """Only sequential assembly propagates windows between distinct slices (C9)."""
        first = self.instance.modules[0]
        second = replace(first, id="second", slice=first.slice + 1)
        instance = replace(self.instance, modules=[first, second], days=2)
        parallel, _ = work_windows(instance)
        sequential, _ = work_windows(replace(instance, policy="sequential"))
        self.assertEqual(parallel[first.id, "assembly"], parallel[second.id, "assembly"])
        self.assertLess(sequential[first.id, "assembly"][1], parallel[first.id, "assembly"][1])
        self.assertGreater(
            sequential[second.id, "assembly"][0], parallel[second.id, "assembly"][0],
        )
        self.assertLessEqual(sequential[first.id, "weld"][1], parallel[first.id, "weld"][1])

    def test_work_calendar_distinguishes_shift_finish_from_next_start(self) -> None:
        """A working-minute boundary may span a closed overnight period (C1–C3)."""
        calendar = WorkCalendar(opening=480, closing=1080)
        boundary = calendar.elapsed(1080)
        self.assertEqual(calendar.elapsed(1440 + 480), boundary)
        self.assertEqual(calendar.finish(boundary), 1080)
        self.assertEqual(calendar.start(boundary), 1440 + 480)

    def test_cost_deadline_keeps_the_exact_boundary(self) -> None:
        """C9e excludes minute 528 and preserves the known 529-minute handoff."""
        routes = deepcopy(self.instance.routes)
        routes["FS"]["trucks"] = 0
        instance = replace(self.instance, routes=routes)
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        solver.parameters.max_time_in_seconds = 10
        impossible = build_model(instance, "cost", finish_limit=528)
        self.assertEqual(solver.solve(impossible.model), cp.INFEASIBLE)
        boundary = build_model(instance, "cost", finish_limit=529)
        self.assertEqual(solver.solve(boundary.model), cp.OPTIMAL)
        self.assertEqual(solver.value(boundary.finish), 529)
        values = [solver.value(value) for value in
                  (boundary.cost, boundary.finish, boundary.parts["first_delivery"])]
        checked = verify(instance, extract(instance, boundary, solver), *values)
        self.assertTrue(checked["passed"], checked["errors"])

    def test_assembly_relaxation_bound_and_replay(self) -> None:
        """The assembly projection bounds the known full optimum and passes C1–C4/C9."""
        built = build_assembly_relaxation(self.instance)
        solver = cp.CpSolver()
        solver.parameters.num_workers = 1
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        finish = solver.value(built.finish)
        self.assertLessEqual(finish, 518)
        checked = verify(self.instance, extract(self.instance, built, solver),
                         None, finish, None, assembly_releases=built.parts["assembly_releases"])
        self.assertTrue(checked["passed"], checked["errors"])

    def test_crane_launch_bound_counts_delayed_crew(self) -> None:
        """One crane can start only one two-person crew during its first four minutes."""
        module = self.instance.modules[0]
        modules = [replace(module, id=f"test-{i}") for i in range(4)]
        assembly = {f"{module.level}:{module.band}": {"effort": 20, "placement": 4}}
        labour = deepcopy(self.instance.labour)
        labour["assembly"].update(core_limit=4, temp_limit=0)
        bands = deepcopy(self.instance.bands)
        bands[module.band]["assembly_crew_limit"] = 2
        instance = replace(self.instance, modules=modules, assembly=assembly, labour=labour,
                           bands=bands, crane_limit=1)
        self.assertEqual(group_work_minutes(instance, modules), 20)
        self.assertEqual(group_work_minutes(instance, modules, placement_ramp=True), 22)

    def test_network_cut_assignment_preserves_kit_availability(self) -> None:
        """Check the large-case cut encoding on a hand-checkable kit."""
        instance = self.instance
        with patch("src.cutting.INDEXED_CUT_LIMIT", 0):
            built = build_model(instance, "makespan")
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 10
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        tables = extract(instance, built, solver)
        result = verify(instance, tables, solver.value(built.cost), solver.value(built.finish),
                        solver.value(built.parts["first_delivery"]))
        self.assertTrue(result["passed"], result["errors"])
        self.assertEqual(result["completion_min"], 518)

    def test_events_at_midnight_count_in_that_snapshot(self) -> None:
        """Check the exact C11 boundary rule for volume-night charges."""
        instance = replace(self.instance, days=2)
        model = cp.CpModel()
        times = (0, 1, 1439, 1440, 1441, 2880)
        values = [_later_midnights(model, instance, model.new_constant(t), str(t))
                  for t in times]
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        self.assertEqual(solver.solve(model), cp.OPTIMAL)
        self.assertEqual([solver.value(value) for value in values], [2, 2, 2, 2, 1, 1])

    def test_capacity_below_module_blocks_welding(self) -> None:
        """All-time factory capacity includes welding work in progress (C10e)."""
        storage = deepcopy(self.instance.storage)
        storage["F"]["capacity"] = next(iter(self.instance.module_volume.values())) - 1
        built = build_model(replace(self.instance, storage=storage), "makespan")
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 10
        self.assertEqual(solver.solve(built.model), cp.INFEASIBLE)

    def test_partial_assembly_occupies_site_overnight(self) -> None:
        """A module in progress is held overnight at the site (C10g–C11)."""
        instance = replace(self.instance, days=2)
        built = build_model(instance, "makespan")
        for day in range(2):
            segment = built.parts["work"][instance.modules[0].id, "assembly", day]
            built.model.add(segment["effort"] == 6)
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 10
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        tables = extract(instance, built, solver)
        result = verify(instance, tables, solver.value(built.cost), solver.value(built.finish),
                        solver.value(built.parts["first_delivery"]))
        self.assertTrue(result["passed"], result["errors"])
        site = next(row for row in tables["midnight_stock"]
                    if row["location"] == "S" and row["day"] == 0)
        self.assertEqual(site["volume_vu"], 180_000_000)
        holding = next(row for row in tables["costs"]
                       if row["category"] == "holding" and row["resource"] == "S"
                       and row["day"] == 0)
        self.assertEqual(holding["cost_cu"], 180_000_000)

    def test_level_can_exceed_factory_buffer(self) -> None:
        """Check storage against concurrent modules, even within a fixed test day."""
        loaded = load_instance(ROOT / STRUCTURE, ROOT / PRODUCTION, ROOT / LOGISTICS,
                               "sequential")
        modules = [replace(module, slice=1) for module in loaded.modules if module.level == 1]
        kind = modules[0].type
        kit = loaded.bom[kind]
        storage = deepcopy(loaded.storage)
        storage["F"]["capacity"] = 800_000_000
        instance = replace(
            loaded, modules=modules, bom={kind: kit}, type_demand={kind: len(modules)},
            module_volume={kind: loaded.module_volume[kind]},
            plate_demand={plate: count * len(modules) for plate, count in kit.items()},
            plate_volume={plate: loaded.plate_volume[plate] for plate in kit}, storage=storage,
        )
        self.assertGreater(len(modules) * instance.module_volume[kind],
                           storage["F"]["capacity"])
        built = build_model(instance, "makespan", plan_case_test(instance))
        solver = cp.CpSolver()
        solver.parameters.num_search_workers = 1
        solver.parameters.max_time_in_seconds = 10
        self.assertEqual(solver.solve(built.model), cp.OPTIMAL)
        tables = extract(instance, built, solver)
        result = verify(instance, tables, solver.value(built.cost), solver.value(built.finish),
                        solver.value(built.parts["first_delivery"]))
        self.assertTrue(result["passed"], result["errors"])

    def test_input_failure_preserves_run_record(self) -> None:
        """A missing workbook still leaves a diagnosable run folder."""
        with TemporaryDirectory() as temporary:
            results = Path(temporary)
            settings = RunSettings(
                STRUCTURE, PRODUCTION, Path("missing.xlsx"), NOTEBOOK, results=results,
            )
            with self.assertRaises(FileNotFoundError):
                run(settings, ROOT)
            folder, = results.iterdir()
            self.assertIn('"status": "ERROR"', (folder / "summary.json").read_text())
            self.assertIn("missing.xlsx", (folder / "logs/run.log").read_text())
