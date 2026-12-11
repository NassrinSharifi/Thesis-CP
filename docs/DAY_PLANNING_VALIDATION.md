# Day-planning validation

Open the [validation notebook](../notebooks/09_day_planning_validation.ipynb)
to read the [recorded run](../results/2026-12-11_121935_439084_day_planning_validation/summary.json)
and reproduce it. The [benchmark driver](../src/day_planning/validation.py)
keeps the existing full-minute reference and daily master. The new
[one-day assembly scheduler](../src/day_planning/assembly_windows.py) builds
only the assembly and placement intervals present in each window.

## What we compared

The standard 28-module case uses the historical day-one workbook snapshot.
The stress case caps assembly at four core workers and zero temporary
workers, with the original 600-minute maximum assembly shift. Its 2,604
required person-minutes exceed the 2,400 that can be supplied on day 1.
The workload inequality proves a two-day lower bound under those settings.

The cold daily master can vary production, staffing, routing and cargo.
It minimizes completion day and then, in a separate run, minimizes cost
under the scenario deadline. Strict reconstruction fixes the cost plan's
daily totals and searches for its timed realization. Its solver statuses
apply to that plan. The full-minute reference minimizes cost under the
same day deadline and receives a verified schedule as a warm start.

The assembly windows start from a verified minute schedule. They fix
cutting, welds and logistics, and preserve the assembly days, crews,
segment lengths and crane assignments. Each window retimes work and
placements, respecting truck arrival times, workforce, level order and
peak site volume. At midnight it records the site stock and remaining
assembly, along with upstream inventories, the last cutting-line
settings and any trucks still occupied by the fixed upstream schedule.
The verifier then replays the whole timetable.

## 28-module results

| Case | Certified earliest day | Global cost lower bound | Best verified cost | Full-minute reference | Assembly windows |
|---|---:|---:|---:|---|---|
| Standard | 1 | 115,454,000 Toman | 158,444,000 Toman | Day 1, 18:00 | Day 1, 17:38 |
| Four assembly workers | 2 | 117,099,347 Toman | 165,895,778 Toman | Day 2, 17:44 | Day 2, 17:44 |

The standard cost gap is 27.13% and the stress-case gap is 29.41%.
Both full-minute cost calls found verified schedules at those costs within
25 solver seconds. The matching global bounds for the day objective and
the verified completion days certify the earliest days. The two dates'
cost optima remain open.

The cold daily cost plan for the standard case returned `UNKNOWN` during
strict reconstruction after 12 solver seconds. The strict check for the
stress plan proved that particular plan infeasible. A fixed-logistics
repair produced the stress-case witness. The one-day windows replayed both
cases independently and carried 19 modules with a total of 1,845 remaining
person-minutes into day 2 of the stress case. These modules had not yet
started assembly. The two-module regression separately checks an unfinished
installation whose crane placement is already complete.

The historical 28-module schedule at 17:10 is still the earlier verified
finish on day 1 and costs 243,049,000 Toman. The 17:38 and 18:00 results
shown above compare the **same lower-cost commitment**. Completion day and
cost are the thesis objectives, with minutes available for replay and
diagnosis.

## Within-day checkpoint comparison

The 28-module pilot split each workday at 12:00 and 15:00. The added
constraints balance material by type through each checkpoint and include
storage, crew workload, truck occupation through return, crane time
remaining in the shift, and installation-level order. Both variants passed
the same day-level decisions to the existing minute reconstruction.

| Input and objective | Day-only strict / repair | Checkpoint strict / repair |
|---|---|---|
| Standard, completion day | Unknown / unknown | Unknown / unknown |
| Standard, cost by day 1 | Unknown / unknown | Unknown / unknown |
| Four assemblers, completion day | Unknown / unknown | Unknown / unknown |
| Four assemblers, cost by day 2 | Infeasible / unknown | Unknown / unknown |

Both variants produced a candidate in each row. Each used four workers,
seed 0, and 8 seconds for the completion-day solve or 12 seconds for
cost. Each minute attempt used 12 seconds. Strict reconstruction held
the daily commitments fixed. Repair relaxed those commitments and widened
the operation day bands by one day. The infeasibility proof applies to
the day-only stress-cost plan with its fixed choices.

Neither variant produced a new independently replayed schedule. Both
previously verified 28-module schedules projected into both planners
with their daily decisions fixed. In the standard cost comparison,
the daily model grew from 551 variables and 774 constraints to 1,865
and 1,945 before presolve. The lower bound stayed at 115,454,000 Toman.
In the four-assembler comparison, both variants verified the known
schedule's projection and the checkpoint cost solve stopped with a
weaker reported lower bound under the allotted time. Keep the checkpoint
option experimental. Use the 28-module case to isolate which daily cut,
route, cargo or staffing commitments prevent reconstruction before
testing checkpoints at full scale.

[Matched run](../results/2026-12-11_172505_383208_28_module_checkpoints/summary.json)
and [verified schedule projection checks](../results/2026-12-11_172505_383208_28_module_checkpoints/projection_checks.json).
Reproduce the experiment with `src.day_planning.validation.run_checkpoint_validation()`.

## Which daily commitments block reconstruction

We reused the two saved day-only cost plans and asked for feasibility
with four workers, seed 0 and 15 solver seconds per arm. Each comparison
reopened only the named group. The operation dates, cut totals, transport
and staffing commitments in the other groups remained fixed. Crane
contracts and each scenario's finish day were held throughout.

| Plan | Strict | Cuts open | Transport open | Staffing open | Operation dates open |
|---|---|---|---|---|---|
| Standard | Unknown | Unknown | Unknown | Unknown | Unknown |
| Four assemblers | Infeasible | Infeasible | Infeasible | Unknown | Unknown |

Both saved plans exceed the amount of welding their planned staff can
finish before the last factory loading start on the final day. The
regular loading shift ends at 16:00 and loading takes eight minutes,
so a module welded that day must be complete by 15:52. Welders can start
at 08:00. The standard plan places 2,112 person-minutes before that
loading start with four welders who can supply at most 1,888. The
four-assembler plan starts 1,080 person-minutes of welding on day 2 with
two welders who can supply at most 944. The shortfalls are 224 and 136
person-minutes before allowing for cut availability or travel. Reopening
only cutting or only transport cannot remove this conflict. The
solver's `UNKNOWN` status for the standard plan does not affect that
arithmetic proof.

The second set of runs used previous verified schedules as hints and
allowed 22 solver seconds per arm. Reopening staffing and transport
together gave a replay-verified standard schedule at day 1, 17:38, for
158,594,000 Toman with the original cut quantities and operation dates.
It used nine welders and nine assemblers and moved some loads to direct
delivery. For the four-assembler case, staffing plus transport and
staffing plus dates each returned `UNKNOWN`. Reopening all three
reproduced a verified day-2 schedule finishing at 17:44 for
165,895,778.461539 Toman. That schedule welded all 28 modules on day 1
and still installed 19 on day 2. The diagnostic does not establish the
smallest repair for either case.

[Single-group runs](../results/2026-12-11_173732_304295_28_module_reconstruction_diagnostics/summary.json),
[combined standard repairs and workload checks](../results/2026-12-11_174108_258120_28_module_reconstruction_diagnostics/summary.json),
and [combined four-assembler repair](../results/2026-12-11_174356_183499_28_module_reconstruction_diagnostics/summary.json).
Reproduce the single-group comparison with
`src.day_planning.reconstruction_diagnostics.run_release_diagnostics()`,
passing the [checkpoint run folder](../results/2026-12-11_172505_383208_28_module_checkpoints).

## Final-day weld-to-loading bound

Constraint R35 makes the final-day welding screen part of the daily
model. It adds one constraint per planning day and reuses the existing
staffing and finish-day variables. For the two 28-module inputs, fixing
the old cost plans now proved infeasible in the daily planner. Fixing the
daily projection of either verified schedule remained feasible with a
cost lower bound no higher than the verified schedule's cost.

| Cost case | Baseline daily bound | Bound with R35 | New plan's welding shortfall | Strict reconstruction with R35 |
|---|---:|---:|---:|---|
| Standard | 115,454,000 Toman | 116,852,000 Toman | 0 person-minutes | Unknown |
| Four assemblers | 117,099,347 Toman | 117,112,660 Toman | 0 person-minutes | Infeasible for the selected plan |

Both daily comparisons used four workers, seed 0 and six solver seconds
per solve. Strict reconstruction used eight seconds per plan. The
constraint screens an identified conflict. The replay results did not
show that it resolves the daily-to-minute handoff for fresh cost plans.
[28-module validation record](../results/2026-12-11_175108_624707_28_terminal_welding/summary.json)

## 432-module smoke test

The cold master reached neither a day candidate nor a cost candidate in
the 20-second settings. The independent assembly-window check started
from the established 12-day witness and solved 12 local windows.
The largest window had 180 original variables and the windows took
approximately 58 seconds in total. The complete replay finished on day 12
at 16:00 for 2,005,410,000 Toman, saving 4,780,000 Toman in assembly/crane
overtime and finishing two minutes earlier than its 12-day seed.

In a [second short run](../results/2026-12-11_123200_140220_day_planning_hinted_master/summary.json),
the planner used the verified schedule as a hint and the existing reduced
presolve settings together. It found a relaxed day-12 cost of approximately
1,272,416,100 Toman in the 20-second setting. Strict reconstruction returned
`UNKNOWN` after roughly 12 seconds. The analytical day bound is six days
and the cost bound for the day-12 deadline is 874,392,000 Toman, a 56.40%
gap to the verified schedule. The retry changes both hinting and presolve,
so it cannot isolate which change helped.

The 180-variable figure describes assembly retiming around a fixed
upstream schedule. The full project-wide search includes additional
decisions and constraints. For the next check, focus on yielding a
reconstructable daily plan without inheriting cut and shipment choices from
the witness. Preserve the existing reference code and input snapshots for
that comparison.
