# Thesis-CP

Standalone CP-SAT project for prefabricated steel gridshell production,
transportation, storage, and construction scheduling.

Status (2026-12-04): the revised mathematical formulation is drafted for
review in `formulation/main.tex` and compiled as `formulation/main.pdf`.
It specifies daily work segments with integer-minute timing, shared labour
and cranes, cutting setup sequences, consolidated transport trips, and
all-time storage capacity. These capabilities are not implemented in code.

Start with `docs/CP_MODEL_PLAN.md`. Agent configuration is under `.agents/`,
with root `AGENTS.md` and `CLAUDE.md` entry points.
Next step: review the formulation and its explicit provisional assumptions
before implementing the optimization model. No optimization runs have occurred.

## Layout

| Folder | Purpose |
| --- | --- |
| `data/raw/` | Unmodified structure and synthetic input workbooks |
| `data/parameters/` | Future reviewed operational and economic parameters |
| `formulation/` | Active mathematical review draft `main.tex` and compiled `main.pdf` |
| `src/` | Future reusable Python modules |
| `notebooks/` | Future experiments and pipeline entry points |
| `tests/` | Future meaningful feasibility and verification checks |
| `results/` | Future dated solver outputs |
| `report/` | Future research reports |
| `docs/` | Plan, project status, and migration provenance |
| `.agents/` | Maintained agent instructions, rules, RTK, skills, and setup audit |
| `.claude/` | Claude entry point and shared rules/skills links |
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


## Documentation maintenance

Keep this README current as the project evolves: update the phase, supported
features, layout, prerequisites, run commands, and validation status when they
change. Keep detailed progress in docs/PROJECT_STATUS.md and modeling
decisions in docs/CP_MODEL_PLAN.md. Planned capabilities are not implemented
capabilities. Agent rules enforce these updates.

Agent setup and global skill migration details are recorded in
`.agents/SETUP_REPORT.md` and `.agents/skill-audit.json`.

## Compile the formulation

From `formulation/`, run the following command twice with the existing
MiKTeX installation (verified with pdfTeX 1.40.28 / MiKTeX 25.12):

```powershell
rtk proxy pdflatex --disable-installer -interaction=nonstopmode -halt-on-error -no-shell-escape main.tex
```

This disables automatic package installation and shell escape. Compilation
uses the existing standard LaTeX packages; no dependencies were added.
The PDF is checked by rendering its pages with the existing Poppler tools.
Mathematical review and document checks are distinct from testing a solver;
the latter must wait for the user's formulation review.
