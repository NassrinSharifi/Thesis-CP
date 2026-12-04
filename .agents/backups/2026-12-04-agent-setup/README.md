# Thesis-CP

Standalone CP-SAT project for prefabricated steel gridshell production,
transportation, storage, and construction scheduling.

Status (2026-12-04): scaffold and agreed modeling plan only. The revised
mathematical formulation and implementation have not been written.

Start with `docs/CP_MODEL_PLAN.md`, then `AGENTS.md`.
Next session: review the mathematical formulation before implementing it.

## Layout

| Folder | Purpose |
| --- | --- |
| `data/raw/` | Unmodified structure and synthetic input workbooks |
| `data/parameters/` | Future reviewed operational and economic parameters |
| `formulation/` | Future active `main.tex` and compiled `main.pdf` |
| `src/` | Future reusable Python modules |
| `notebooks/` | Future experiments and pipeline entry points |
| `tests/` | Future meaningful feasibility and verification checks |
| `results/` | Future dated solver outputs |
| `report/` | Future research reports |
| `docs/` | Plan, project status, and migration provenance |
| `archive/rev3/` | Historical CP code, formulation, data, notebook, results, instructions |

The archive preserves the old project-relative layout. Its notebook expects
its working directory to be `archive/rev3/notebooks/`. It is a historical
reference, not the implementation of the new plan. Its case-study parameter
values remain placeholders. No optimization runs were performed during setup.

Use the existing `MS_Thesis` environment; no environment or packages were
created or installed. `requirements.txt` lists the CP/data/plotting libraries
already declared by the original project; it is not a tested environment lock.

The separate thesis vault remains at `D:\thesis-vault`. Add this project folder
and that vault to your app project when ready. This setup did not alter the
vault, create an app project, initialize Git, or copy the original Git history.

All transferred files were copied; originals in `D:\My_Python_Projects\Thesis`
remain intact. See `docs/MIGRATION.md` and its checksum manifests.
