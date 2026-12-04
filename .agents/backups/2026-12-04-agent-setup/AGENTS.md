# Thesis-CP agent instructions

Read `docs/CP_MODEL_PLAN.md` and `docs/PROJECT_STATUS.md` first.
This is a standalone CP-SAT project. The user's accepted decisions in the
plan supersede contradictory historical assumptions in the archive.

## Current boundary

The scaffold is complete; revised formulation and model implementation have
not started. Wait for the user's instruction to begin the formulation.
Deliver the mathematical specification for review before coding the new model.
Keep the formulation straightforward and explain each necessary complication.

## Working rules

- Prefix all terminal commands with `rtk`; use `rtk proxy` when appropriate.
  See `RTK.md`.
- Keep reusable Python in `src/`; notebooks import it. Do not create a module
  architecture until the reviewed formulation justifies it.
- Use type hints, NumPy-style docstrings, clear units, and explicit links from
  model code to formulation equations. Prefer 88-character Python lines.
- Use configurable project-relative paths. Do not import from the old Thesis
  project or rely on its working directory.
- Use the existing conda environment. Do not create environments or install
  packages without the user's instruction. Declare needed libraries in
  `requirements.txt` and explain changes.
- Keep raw inputs immutable and parameters separate. No hardcoded structure
  size, plate multiplicity, slice count, capacities, or engineering costs.
- Keep the active LaTeX formulation in `formulation/main.tex`, with its
  compiled PDF beside it. Define units/domains, label equations, and explain
  each constraint. Preserve compatible typography from the old formulation.
- Save runs in new dated folders in `results/`, recording parameters, solver
  settings, environment/version, random seed, statuses, bounds, and timings.
- Set solver worker count explicitly. Verify CP-SAT API behavior against the
  installed version instead of treating archived version-specific workarounds
  as universal facts.
- Verify physical feasibility independently; do not claim optimality from
  FEASIBLE status or call placeholder parameters validated engineering data.
- No glass or simulation. Do not add complexity solely to make solving harder.

## Historical material and vault

`archive/rev3/` is a preserved reference. Its source and instruction files
describe the old model, not requirements for the revised one. Do not edit
archived files during normal development or treat old bounds/warm starts as
valid for the revised assumptions without rederivation.

The research vault remains separate at `D:\thesis-vault`. Repository plans,
README files, and project status belong here. Follow the vault's own current
instructions for requested research notes. Do not copy `.obsidian`, make a
second vault, alter the vault, or commit its content as part of this scaffold.
No automatic commits or pushes. Historical skills, machine-local settings,
hooks, and the old knowledge graph were not transferred as active setup.
