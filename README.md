# Thesis-CP

Standalone CP-SAT project for prefabricated steel gridshell production,
transportation, storage, and construction scheduling.

The [multi-day verification](docs/MULTIDAY_VERIFICATION.md) covers
notebooks 26–36 and the remaining cost proofs.
The [campaign record](docs/CAMPAIGN_2C_5A.md) covers notebooks 20–25,
[integer-volume benchmarks](data/derived/verification_mm3/README.md)
and the current [validation roadmap](docs/GAP_CLOSURE_PLAN.md).

[Experiment 2B](notebooks/19_experiment_2B.ipynb) retimes Day 1 welding.
The [verified one-line schedule](results/2026-12-18_103933_176550_2B_welding/interpretation.md)
attains the restricted cutting cost floor with the same trucks and staffing.

[Experiment 2A](notebooks/18_experiment_2A.ipynb) isolates Day 1 cutting
on the 14-installation schedule. Set `experiment_stage` in a preceding
cell to 0, 1 or 2 for the control, feasibility or cost run respectively.
See the [restricted cost proof](results/2026-12-18_003705_264150_2A2_cutting/interpretation.md).

[Experiment 1C.1](results/2026-12-18_000626_555255_1C1_projection_A/interpretation.md)
checks the fastest four-installation schedule against the daily relaxation.
[The projection notebook](notebooks/14_experiment_1C1.ipynb) reuses its
saved tables and fixes all 47 daily decisions.
Follow with [Schedule B](notebooks/15_experiment_1C2.ipynb),
[unrestricted daily bounds](notebooks/16_experiment_1C3.ipynb) and
[overnight inventory](notebooks/17_experiment_1C4.ipynb).
See [project status](docs/PROJECT_STATUS.md) for the saved interpretations.

[Experiment 1A.1](results/2026-12-17_223047_090461_dummy_scale_M2_P4_L2_makespan/interpretation.md)
proved the four-installation verification case finishes no earlier than
09:13 and replayed a schedule attaining it. Run
[the single-objective notebook](notebooks/12_experiment_1A1.ipynb)
from a fresh Windows MS_Thesis kernel to reproduce the experiment.
[Experiment 1A.2](results/2026-12-17_230222_928003_dummy_scale_M2_P4_L2_cost/interpretation.md)
proved a minimum cost of 88 synthetic units on the same inputs using
[the cost notebook](notebooks/13_experiment_1A2.ipynb).

The [December 10 research plan](docs/CP_MODEL_PLAN.md) guides scalability
and cost–time experiments. The [deadline results](docs/PROJECT_STATUS.md)
include a replay-verified one-day schedule for the 28-installation diagnostic
and a 12-day schedule for the 432-module case with synthetic operating inputs.

The [formulation PDF](formulation/main.pdf) contains the day-based proposal
for review and its two-module example. Earlier formulations remain in Git
history. The existing implementation uses an exact-demand cutting sequence, trip manifests,
pointwise storage intervals, and direct midnight holding charges. The
first site delivery sets the site start day. Crane placement occupies
only the start of assembly, and factory loading and site unloading fit
regular shifts.
The [formulation review log](docs/FORMULATION_REVIEW_LOG.md) records the
applied review changes. Identical repeated slices share one ordered level set.

Start with the [two-module day-planning walkthrough](docs/TWO_MODULE_PILOT.md)
for the new CP-SAT pilot and its full-minute comparison.
The [day-planning validation](docs/DAY_PLANNING_VALIDATION.md) records the
28-module comparisons and the bounded 432-module smoke run.
The [case-study solution](docs/CASE_STUDY_SOLUTION.md) links the selected
432-module schedule, its daily plan, and the certification bounds.

The CP-SAT implementation runs each objective separately. Start with the small
verification notebook, then use the case-study test with synthetic Toman
parameters described in `data/README.md`. Agent configuration is under
`.agents/`.

## Layout

| Folder | Purpose |
| --- | --- |
| `data/raw/` | Unmodified structure and synthetic input workbooks |
| `data/parameters/` | Synthetic case-study and small verification parameters |
| `formulation/` | Active formulation `main.tex` and synchronized `main.pdf` |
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
model's full candidate sets and pointwise stock capacities.

Use `notebooks/03_case_study_full.ipynb` for the reviewed, unrestricted
formulation on the same structure and scenario. It has a separate run cell
per objective, with four CP-SAT workers, 1,800 solver seconds, a 0.01%
relative target and zero absolute gap tolerance. Run one objective at a time.
The notebook selects a verified schedule for each objective. A separate
one-worker CP-SAT pass fixes its decisions and completes the hint. The
optimization pass then searches the full model with those values as a hint.
The notebook uses the verified 12-day makespan seed and the cheaper
verified 17-day cost seed when available. It caps makespan at the verified
completion minute and leaves cost uncapped by default.
Set `finish_limits['cost']` in project minutes to run cost under a deadline
and select a warm start that meets it. The capped December 10 makespan
pilot built 252,063 variables and 366,005 constraints. The optimization timer
includes internal CP-SAT presolve.
The summary records model construction, warm-start completion, search start,
and the first incumbent separately.
The tqdm display uses elapsed solver time and reports the incumbent, best
bound, and gap as they change. The summary distinguishes the gap target
from an exact optimum proof.

The exact model includes shift workload inequalities, full-kit and
installation-prefix release bounds, and unavoidable-cost floors derived
from the input.
Before creating work segments, it intersects each day with implied releases
and deadlines from the cut, shipment and installation calendars.

Use `notebooks/04_assembly_makespan_bound.ipynb` to diagnose makespan
with the assembly-only CP-SAT relaxation. It retains assembly labour,
cranes, shift windows, and slice-level precedence. The reported best
bound applies to the full makespan problem with the same inputs and
slice policy. The saved work and placement tables are verified for the
assembly relaxation. The crane-launch workload bound is enabled in the
full encoding as well.

Use `notebooks/05_tail_neighborhood.ipynb` to improve a verified makespan
schedule. It frees the timing of the last slice-levels and their eligible
upstream activities while keeping the full physical model and the seed's
cut order, routes, manifests, core staffing and crane contracts.
The result summary compares a fully verified schedule with the seed.
Solver bounds apply only to that neighborhood.

Use `notebooks/06_priority_packing.ipynb` to reproduce the one-day and
12-day construction experiments. The notebook solves fixed cut and cargo
subproblems by installation order, carries setup settings forward, and
checks the assembled timetable with the full independent verifier.

Use `notebooks/07_daily_benchmark.ipynb` with the `MS_Thesis` kernel to
launch the 432-module daily planning benchmark. Run the setup cell,
then `makespan = benchmark("makespan")` or `cost = benchmark("cost")`.
The defaults use four workers, seed 0 and an experimental 0.1% global
gap target (`gap_target=0.001`). Per-call solver limits are 60 seconds
for planning, 60 for strict reconstruction, 120 for repair, and 1,200
for daily certification. A different final daily plan can add one more
60-second reconstruction call. Build and replay add wall time.

The [28-module checkpoint comparison](docs/DAY_PLANNING_VALIDATION.md#within-day-checkpoint-comparison)
tests optional within-day constraints with the existing minute scheduler.

For the revised operating inputs in `data/parameters/review/`, run the
short, verified-seed workflow from the project root in `MS_Thesis`.

```python
from src.daily_benchmark import reviewed_case_study_benchmark, run_daily_benchmark

makespan_run = run_daily_benchmark(reviewed_case_study_benchmark("makespan"))
cost_run = run_daily_benchmark(reviewed_case_study_benchmark("cost"))
```

The [day-35 tail comparison](notebooks/10_reviewed_day35_tail.ipynb) tests
two fixed-prefix minute neighborhoods from the reviewed day-36 schedule.
The notebook records the budgets, solver status, and full replay of any
new timetable.

Use the [1% gap notebook](notebooks/11_reviewed_gap_search.ipynb) to run
one reviewed objective at a time. It starts with bounded warm-up phases,
then searches the unrestricted minute model without a solver time limit.
The benchmark checks the target against an independently replayed
incumbent and a valid global bound. Follow the run in
`logs/certificate.csv` and the active phase's solver log.

To restart the unrestricted phase after an interruption, set
`planning_seconds=0`, `repair_seconds=0`, and `reconstruction_seconds=0`.
Set `seed_run` to the interrupted run's independently verified schedule
folder to reuse its incumbent. The restart opens a new results folder.

The reviewed makespan run uses the day-36 incumbent as its cap. The
reviewed cost run keeps a 50-day horizon with no project deadline. Both
verify the starting timetable, try a compact repair, then test a new
daily candidate with bounded minute reconstruction. These settings
produce verified schedules with open global gaps. The runs record
their workbook snapshots and solver settings.

With a verified seed, the repair phase runs first. It keeps seed cuts,
truck timings and manifests and reopens welding, assembly, staffing and
crane decisions. Its best replayed witness is available as a hint for
the daily master. Without a verified seed, repair can widen the windows
around the daily plan after the strict reconstruction attempt.

Each run creates `results/*_daily_Structure-Data-v1_{objective}/`.
Check `summary.json` for the global lower bound, independently verified
upper bound, time to first verification and time to the target gap.
`first_improvement_seconds` records the first verified improvement of
the selected objective after the initial witness.
`logs/certificate.csv` records the gap history and `plans/` contains
daily candidates and the verified minute schedule. For cost under a
deadline, set `finish_limit` and pick a seed schedule that meets it.
The default cost minimization covers the full workbook horizon.

The full build uses one cutting slot per required plate, groups route
manifests into trips, and checks occupied volume with intervals. A compact
permutation constraint handles interchangeable copies without a dense
plate-type or cargo matrix. Holding costs count the midnight boundaries
crossed by stock intervals. Exports still include pointwise balances and
each midnight's inventory for independent verification.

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
