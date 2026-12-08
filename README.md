# Thesis-CP

Standalone CP-SAT project for prefabricated steel gridshell production,
transportation, storage, and construction scheduling.

Status (2026-12-08): the annotated review and subsequent walkthrough are incorporated into
`formulation/main.tex` and its compiled `formulation/main.pdf`. The draft
uses type counts for stock and truck loads, minute timing for work and
deliveries, and aggregate storage capacity at all times. The first site
delivery sets the site start day. Crane placement occupies only the start
of assembly, and factory loading and site unloading fit regular shifts.
The [formulation review log](docs/FORMULATION_REVIEW_LOG.md) records the
applied review changes. Identical repeated slices share one ordered level set.

The CP-SAT implementation runs each objective separately. Start with the small
verification notebook, then use the case-study test with synthetic Toman
parameters described in `data/README.md`. Agent configuration is under
`.agents/`.

## Layout

| Folder | Purpose |
| --- | --- |
| `data/raw/` | Unmodified structure and synthetic input workbooks |
| `data/parameters/` | Synthetic case-study and small verification parameters |
| `formulation/` | Active mathematical review draft `main.tex` and compiled `main.pdf` |
| `src/` | Excel loader, model, schedule checker, run driver, and exports |
| `notebooks/` | Editable run settings and pipeline entry point |
| `tests/` | Feasibility and run-archiving checks |
| `results/` | One timestamped folder per objective run |
| `report/` | Future research reports |
| `docs/` | Plan, project status, and migration provenance |
| `.agents/` | Maintained agent instructions, rules, RTK, skills, and setup audit |
| `.claude/` | Claude entry point and shared rules/skills links |
| `archive/rev3/` | Historical CP code, formulation, data, notebook, results, instructions |

The archive preserves the earlier project-relative layout. Its notebook expects
its working directory to be `archive/rev3/notebooks/`. Its case-study parameter
values remain placeholders.

Use the existing `MS_Thesis` environment. The small verification runs use
OR-Tools 9.15.6755.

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

## Run and inspect the model

1. Select the `MS_Thesis` Python kernel in
   `notebooks/01_model_verification.ipynb`.
2. Set the workbook paths, objective or objectives, slice policy, time limit
   in seconds, relative/absolute gap, worker count, seed, and console logging
   in the first code cell. An absolute gap is in cost quanta for cost and
   minutes for makespan.
3. Save the notebook and run its cells. The defaults use the smallest scaling
   workbook and the filled synthetic parameters.

Use `notebooks/02_case_study_test.ipynb` to run the real structure with
synthetic Toman inputs. The test schedules all 432 modules. It fixes a day
per slice-level, cut sequences and truckload membership to keep the candidate
set small. The solver still chooses route, staffing, crane assignment, and
within-day timing. A separately logged feasibility pass checks a direct-route
schedule before supplying it as a solver hint. Cumulative inventory intervals
check each plate and module against its buffer at every minute, including when
a level's total volume exceeds that buffer. All occupied volume clears each day;
the test has zero overnight holding cost. Any bound or proof reported is
for this restricted candidate set. The small notebook exercises the reviewed
model's full candidate sets and stock reservoirs.

Use `notebooks/03_case_study_full.ipynb` for the reviewed, unrestricted
formulation on the same structure and scenario. It has a separate run cell
per objective, with 1,800 solver seconds, a 0.01% relative target and zero
absolute gap tolerance. Run one objective at a time. Model construction
precedes the search timer and may need a higher-memory machine at this size.
The tqdm display uses elapsed solver time and reports the incumbent, best
bound, and gap as they change. The summary distinguishes the gap target
from an exact optimum proof.

Open `summary.json` in a run folder for the result, solver settings, notebook
and input provenance, and artifact paths. `logs/solver.log` is the CP-SAT
search log, even with notebook console logging disabled.
`logs/progress.csv` records the search incumbents, `logs/bounds.csv`
records bound improvements, and `logs/run.log` records the pipeline
stages and failures. Both objective values are saved whenever the solve
returns a schedule, along with schedule CSVs and `verification.json`.
Plots show each resource and storage location separately, plus daily work
and completions, trips by route, cost breakdown, and search progress. Use
`src.results.regenerate_plots(run_folder)` to recreate plots from the saved
tables in a new plot folder. An unsuccessful run still has a summary and
pipeline log.

From the project directory with `MS_Thesis` active, run the focused checks
with `rtk proxy python -m unittest discover -s tests -v`.

## Compile the formulation

From `formulation/`, run the following command twice with the existing
MiKTeX installation (verified with pdfTeX 1.40.28 / MiKTeX 25.12):

```powershell
rtk proxy pdflatex --disable-installer -interaction=nonstopmode -halt-on-error -no-shell-escape main.tex
```

This disables automatic package installation and shell escape. Compilation
uses the existing standard LaTeX packages; no dependencies were added.
The PDF is checked by rendering its pages with the existing Poppler tools.
