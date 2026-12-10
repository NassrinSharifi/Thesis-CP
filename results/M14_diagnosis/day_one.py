"""Probe feasibility of finishing in the first day with the full scheduling decisions."""
from pathlib import Path
from tempfile import TemporaryDirectory
from openpyxl import load_workbook
from src.solve import RunSettings, run
base = next(Path("results").glob("*180827_*")) / "inputs"
with TemporaryDirectory() as temp:
    w = load_workbook(next((base / "production").glob("*.xlsx")))
    w["Project"]["B2"] = 1
    p = Path(temp) / "production_one_day.xlsx"
    w.save(p)
    run(RunSettings(next((base / "structure").glob("*.xlsx")), p,
        next((base / "logistics").glob("*.xlsx")), Path("notebooks/03_case_study_full.ipynb"),
        results=Path("results/M14_diagnosis/day_one"), policy="sequential",
        currency="Toman", workers=4, time_limit_s=90, objective="makespan",
        cp_model_probing_level=0))
