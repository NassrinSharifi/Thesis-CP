"""Compare a two-day construction hint with the original ten-day hint."""
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from src.case_test import plan_case_test
from src.solve import RunSettings, run

root = Path("results/M14_diagnosis")
baseline = next(Path("results").glob("*180827_*"))
def snapshot(kind):
    return next((baseline / "inputs" / kind).glob("*.xlsx"))

def packed_plan(instance):
    # Choose seed days by slice. The solver still uses the original levels.
    return plan_case_test(replace(instance, modules=[
        replace(module, level=0) for module in instance.modules
    ]))

settings = RunSettings(
    snapshot("structure"), snapshot("production"), snapshot("logistics"),
    Path("notebooks/03_case_study_full.ipynb"), results=root, policy="sequential",
    currency="Toman", workers=4, time_limit_s=120, cp_model_probing_level=0,
)
with patch("src.solve.plan_case_test", packed_plan):
    seed = run(replace(settings, case_test=True, time_limit_s=20))
for objective in ("makespan", "cost"):
    run(replace(settings, objective=objective, warm_start_run=seed))
