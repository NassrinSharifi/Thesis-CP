"""Regression cases for minute-level handoffs and saved-run diagnostics."""

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from ortools.sat.python import cp_model as cp

from src.case_test import plan_case_test
from src.instance import load_instance
from src.model import build_model
from src.schedule import extract, verify
from src.solve import RunSettings, run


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
        tables["cargo"][1]["quantity"] += 1
        result = verify(instance, tables, *values)
        self.assertFalse(result["passed"])
        self.assertTrue(any("balance" in error for error in result["errors"]))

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
