# Project status

2026-12-18 — The [multi-day verification](MULTIDAY_VERIFICATION.md)
supersedes the calendar decision below. The earliest completion day is
proved through 14 installations. Flexible-horizon costs are proved for
4, 6, 8 and 10. Cost proofs remain open for 12 and 14, as do the separate
earliest-day costs for 8 and 10. Do not assume a cost tolerance.
Case-study readiness remains pending.

2026-12-18 — Option A approved and applied. Resume at the [5A calendar
decision](CAMPAIGN_2C_5A.md). Eight installations fit Day 1. Their
one-day cost is bounded by 176 and 249. Continue diagnosing this gap
before scaling cost. The 12 and 14 installation one-day verification
scenarios are provably infeasible. No case-study inputs changed.

2026-12-18 — [Experiment 2B](../results/2026-12-18_103933_176550_2B_welding/interpretation.md)
proved a restricted cutting optimum of 18,120,000 Toman by retiming
Day 1 welding with unchanged staffing and dispatch. One line sufficed
with four extra changes. Replay improved the archived 14-installation
project upper bound to 112,841,883.643756 Toman. FW-1 has no time buffer.
The unrestricted cost optimum remains open.

2026-12-18 — Experiment 2A on the archived 14-installation instance.
The [control](../results/2026-12-18_003625_223251_2A0_cutting/interpretation.md)
reproduced the original 56 cuts. [Two lines](../results/2026-12-18_003634_155786_2A1_cutting/interpretation.md)
were necessary and sufficient with welding starts fixed.
[Batching by first deadline](../results/2026-12-18_003705_264150_2A2_cutting/interpretation.md)
proved a restricted cutting optimum of 21,904,000 Toman. Full replay
saved 6,344,000 Toman with no downstream changes. Global cost remains open.

2026-12-18 — The [Schedule B projection](../results/2026-12-18_001723_653487_1C2_projection_B/interpretation.md)
preserved 88 units. Unrestricted daily bounds were
[09:02](../results/2026-12-18_001755_531826_1C3_daily_makespan/interpretation.md) and
[88 units](../results/2026-12-18_001755_814224_1C3_daily_cost/interpretation.md), both equal to the initial floors.
The [14-installation overnight check](../results/2026-12-18_001912_282920_1C4_overnight_14/interpretation.md)
preserved stock and unfinished assembly across midnight. The restricted
cutting estimate was 11,408,000 Toman below replay. Global validity and
the feasibility of that line consolidation remain open.

2026-12-18 — [Experiment 1C.1](../results/2026-12-18_000626_555255_1C1_projection_A/interpretation.md)
preserved all 47 fixed daily decisions of Schedule A. The restricted
daily cost was 158 versus 163 in replay. Three changes would delay the
first kit until 08:31. Overnight inventory remains untested by this case.

2026-12-17 — [Experiment 1A.2](../results/2026-12-17_230222_928003_dummy_scale_M2_P4_L2_cost/interpretation.md)
passed. Unrestricted cost search without hints attained the analytical
floor of 88 synthetic units in 1.02 solver seconds. Replay confirmed a
Day 1 finish at 09:56. No additional deadline solve is needed for this
one-day workbook.

2026-12-17 — [Experiment 1A.1](../results/2026-12-17_223047_090461_dummy_scale_M2_P4_L2_makespan/interpretation.md)
passed. Unrestricted minute search without a supplied schedule proved
553 minutes from midnight in 4.51 seconds on one worker. Independent
replay passed. This one-day fixture leaves multi-day performance open.
Stopped before cost optimization.

Updated: 2026-12-11. The [day-based formulation](../formulation/main.pdf)
documents the daily constraints, short-window interface, and procedure
for failed checks. The [two-module pilot](TWO_MODULE_PILOT.md) implements
day planning and short-window scheduling in CP-SAT for the fixed-fabrication
example. It matches the full-minute reference on all six scenario/finish-day
comparisons. Earlier formulations remain in Git history.

The [28-module validation and 432-module smoke](DAY_PLANNING_VALIDATION.md)
certify the 28-module standard case at one day and the four-worker stress
case at two days. The short assembly windows independently replay both
scenarios and a fixed-logistics 432-module witness. The inexpensive daily
cost candidates remain unresolved or infeasible in strict minute
reconstruction. The 432-module global optimum remains open.

The [case-study solution](CASE_STUDY_SOLUTION.md) now records the selected
432-module schedule at 1,805,020,579.503324 Toman on day 12. Full replay
passed. The global 11-day test and the restricted 216-module tail test
both finished with unresolved feasibility. The formulation is frozen
for this case-study baseline.

The December 10 daily relaxation, full-horizon minute reconstruction and
compact seed repair are implemented. The earlier full runs finished with
open global gaps. The December 9 results below are the comparison baseline.

## December 11 checkpoint pilot

The [28-module checkpoint comparison](DAY_PLANNING_VALIDATION.md#within-day-checkpoint-comparison)
tested both objectives on the standard and four-assembler inputs. Neither
planner's candidates yielded a new verified minute schedule within the
matched strict and repair budgets. Both verified reference schedules
projected into the checkpoint planner. The option remains experimental
and the 432-module case was outside this trial's scope.

The follow-up [reconstruction diagnostic](DAY_PLANNING_VALIDATION.md#which-daily-commitments-block-reconstruction)
found final-day welding shortfalls of 224 and 136 person-minutes before
factory loading. Reopening staffing and transport yielded a verified
standard schedule. The four-assembler trial recovered a verified
schedule when staffing, transport and dates were reopened together.
Both repairs kept the original cut totals.

## December 11 reviewed 432-module workflow

The [day-35 tail comparison](../results/2026-12-11_184300_458572_reviewed_day35_tail_comparison/summary.json)
held the first 31 days of the verified revised-input schedule fixed. With
two workers, seed 0 and 25 solver seconds per arm, both the fixed-manifest
and reopened-manifest neighborhoods returned `UNKNOWN`. Reopening cargo
and allowing an additional earlier departure day for trips serving the
final two installation levels grew the 72-module tail from 5,691 variables
and 7,876 constraints to 6,695 and 9,204. In the
[day-36 positive control](../results/2026-12-11_184454_544370_reviewed_day36_tail_positive_control/summary.json),
the reopened 36-module tail independently replayed at 51,411 minutes.
The day-35 experiment leaves the verified makespan and global lower bound
unchanged. Reproduce it from the
[tail comparison notebook](../notebooks/10_reviewed_day35_tail.ipynb).
Repeating both arms with 120 solver seconds each again returned
`UNKNOWN` without a verified day-35 schedule.
[120-second tail comparison](../results/2026-12-11_184751_868291_reviewed_day35_tail_comparison/summary.json).

The [reviewed 1% gap notebook](../notebooks/11_reviewed_gap_search.ipynb)
sets the verified project-gap target to 0.01 and runs unrestricted minute
search without a solver time limit after the bounded warm-up phases.
During unrestricted search it saves independently replayed incumbent
improvements and records global bound updates in the certificate log.
Smoke tests of this stopping and reporting workflow certified both
objectives on the two-module synthetic input.

With a 180-second daily planning setting, neither objective raised its
global lower bound. The makespan plan improved to a relaxed 50,977 minutes
and proved infeasible under strict reconstruction. The verified makespan
remains 51,411 minutes with a 53.90% gap. The cost run's 90-second compact
repair verified 3,038,880,789.259344 Toman at minute 52,851 on day 37,
saving 148,429,019.868456 Toman and reducing the global gap to 60.55%.
The 1% notebook now starts from that cost witness.
[Longer makespan run](../results/2026-12-11_185152_599436_daily_Structure-Data-v1_makespan/summary.json)
and [longer cost run](../results/2026-12-11_185542_229252_daily_Structure-Data-v1_cost/summary.json).

[The final-day welding test](DAY_PLANNING_VALIDATION.md#final-day-weld-to-loading-bound)
excluded the two diagnosed cost plans and preserved the two verified
28-module projections. It added one inequality per day, with no new
variables. Independent minute checks of fresh daily plans still did
not produce a new timetable under the short budgets.

On the 432-module workbooks, both reviewed runs verified their starting
schedules in under 0.3 seconds. The 36-day makespan daily build had
203,090 variables and 225,311 constraints. It finished with the verified
day-36 incumbent and a global lower bound of day 17 (23,703 minutes).
The 50-day cost daily build had 300,995 variables and 338,784 constraints.
Within the 15-second compact repair setting it verified a lower-cost
day-37 timetable at 3,187,309,809.127800 Toman. The cost lower bound
remains 1,198,818,000 Toman. Both full daily candidates returned
`UNKNOWN` in strict and widened minute reconstruction.

A separate 27,276-variable cost repair held the day-36 schedule's cuts,
routes, loads and truck timing fixed. It verified a cost of
3,200,650,178.010324 Toman at the same finish, a saving of
17,274,751.881676 Toman from that seed. These are executable alternatives.
Global optimality and reconstruction of substantially different
daily plans remain open.

[Capped makespan run](../results/2026-12-11_175203_199116_daily_Structure-Data-v1_makespan/summary.json),
[50-day cost run](../results/2026-12-11_175334_414504_daily_Structure-Data-v1_cost/summary.json),
and [day-36 cost repair](../results/2026-12-11_175406_661620_432_day36_seed_cost/summary.json).
Use `reviewed_case_study_benchmark` to reproduce both objectives from
the best replayed schedules.

## December 11 revised operating-input scenario

The two workbooks under `data/parameters/review/` load all 432 modules.
The site holding tariff is 18,000 Toman/m³/night and the workbook horizon
is 40 days. The revised workload includes 1,728 cuts, 33,060 welding
person-minutes, 53,380 assembly person-minutes, and 6,460 crane-minutes.
The coupled release and workload bound is minute 23,703 on day 17.

For makespan, use the verified finish at minute 51,411 (day 36 at 16:51)
as the solver cap. This is an incumbent-derived search limit. The full
project replay passed after retiming the final 36 modules within a
fixed-prefix neighborhood. The day-35 neighborhood check timed out, so
the global makespan remains between days 17 and 36. The capped daily model
had 203,090 variables and 225,275 constraints before presolve, versus
231,155 and 257,823 at the full 40-day horizon. Strict reconstruction of
the capped run's new daily candidate was infeasible under its fixed choices.

[Day-36 schedule and replay](../results/2026-12-11_165643_002726_review_priority_packing/targeted_makespan_checks/prefix_34_through_36/summary.json),
[day-35 neighborhood check](../results/2026-12-11_165643_002726_review_priority_packing/targeted_makespan_checks/prefix_31_through_35/summary.json),
and [capped makespan benchmark](../results/2026-12-11_170505_563259_daily_Structure-Data-v1_makespan/summary.json).

A separate, unseeded full-case test capped the daily planner at day 35.
It built 196,235 variables and 217,368 constraints and entered search after
18.61 seconds. It returned `UNKNOWN` after 65.54 solver seconds with four
workers and seed 0. The run produced neither a daily candidate to
reconstruct nor an infeasibility proof. The global bound stayed at minute
23,703, and the verified day-36 schedule remains the incumbent.
[Full-case day-35 run](../results/2026-12-11_171355_399495_daily_Structure-Data-v1_makespan/summary.json).

Cost comparisons use their own horizons. Reopening labour and crane
timings around fixed cutting and shipping decisions gave verified costs
of 3,195,151,284.030520 Toman at day 37 and 3,371,097,202.894468 Toman at
day 40 from different starting schedules. The day-36 makespan incumbent
costs 3,217,924,929.892000 Toman. These are costs of executable alternatives
with open optimality gaps. A 50-day cost trial with two core welders and
three core assemblers verified a 46-day warehouse-enabled plan at
3,476,203,000 Toman. Direct-only daily packing exhausted 40 days and
verified a 46-day plan at 3,697,588,000 Toman with a 50-day horizon.
Both construction trials restrict scheduling to batches that complete each
day. The longer-horizon cost trial leaves the unrestricted cost optimum
open.

[Day-37 cost run](../results/2026-12-11_165643_002726_review_priority_packing/cost_day_37/summary.json),
[day-40 cost run](../results/2026-12-11_165420_641609_review_priority_packing/cost_day_40/summary.json),
[50-day cost trial](../results/2026-12-11_170203_003473_review_cost_horizon/low_core/summary.json),
and [direct-only comparison](../results/2026-12-11_165905_984933_review_direct_only_wider/direct_only/summary.json).

The four-module check with revised tariffs matched the exact cost after
one-day widened reconstruction. Strict reconstruction of the daily cost
plan proved infeasible under its fixed decisions. The two exact objective
schedules passed independent replay, and all 20 regression tests passed.

## December 10 stronger bounds and compact minute repair

| 432-module objective | Best verified upper bound in smoke | Global lower bound | Gap | Time to verified improvement |
|---|---:|---:|---:|---:|
| Makespan | 16,792 min | 8,000 min | 52.36% | 23.53 s |
| Cost | 1,913,870,000 Toman | 869,542,000 Toman | 54.57% | 23.85 s |

For each objective, the smoke used four workers, seed 0, 22 solver
seconds for compact repair, 25 for daily planning and five for strict
reconstruction. Compact repair built 28,344 variables and 36,471
constraints for makespan, and 29,339 variables and 37,865 constraints
for cost. It built in under one second for each. Both independently
verified schedules retain their seed cuts and truck trips. Makespan
improved by ten minutes. The cost schedule finishes at minute 23,998
and saves 85,000 Toman in assembly overtime. The cost bound rose by
13,052,000 Toman from the strengthened activation, overtime and payroll
workload calculation. The daily master found a plan for each objective.
Both short strict minute solves returned `UNKNOWN`.

Compact makespan repair starts with 2,810 Boolean and 25,534 other
integer variables. Its initial presolved representation has 35,628
Boolean and 11,120 other integers with 427,716 constraints. Compact
cost repair starts with 2,882 Boolean and 26,457 other integers.
Presolve yields 38,115 Boolean and 11,907 other integers with 476,468
constraints. The solver adds clauses during presolve, then propagates
them further during search. The makespan repair's process peak was
approximately 0.73 GiB. The cost repair ran second in the same process,
so its recorded peak also includes the earlier makespan phases.

An additional 20-second daily feasibility check at the old 8,000-minute
makespan floor ended `UNKNOWN`. This case-study bound stays at 8,000.
In the one-truck exact regression, the prefix bound accounts for the
second dispatch waiting on the truck's return. All 16 tests passed,
including overnight seeded repair and independent objective replay.
The earlier four-to-eight-worker comparison established no reliable
speedup. The benchmark keeps four workers on the present laptop.

[Revised makespan smoke](../results/2026-12-10_211216_893920_daily_Structure-Data-v1_makespan/summary.json),
[revised cost smoke](../results/2026-12-10_211321_218918_daily_Structure-Data-v1_cost/summary.json)
and [short makespan deadline check](../results/2026-12-10_211446_675525_daily_Structure-Data-v1_makespan/summary.json).

## December 10 full daily benchmark

| Objective | Wall time | Seed reverified | Best daily candidate | Verified upper bound | Global lower bound | Gap |
|---|---:|---:|---:|---:|---:|---:|
| Makespan | 26 min 6 s | 0.32 s | 13,704 min | 16,802 min | 8,000 min | 52.39% |
| Cost | 26 min 23 s | 0.75 s | 1,131,509,161.914450 Toman | 1,913,955,000 Toman | 856,490,000 Toman | 55.25% |

Both runs used four workers, seed 0 and a 1,200-second daily certification
setting. The certification phases entered search after about 10 seconds
for makespan and 17 seconds for cost. They improved their relaxed
candidates from 16,415 minutes and 1,378,568,756.095875 Toman, respectively.
The global bounds stayed at the analytical floors throughout.

Initial strict and repair calls returned `UNKNOWN` for both objectives.
Presolve proved the final makespan reconstruction infeasible for its
fixed reconstruction choices. The final cost reconstruction returned
`UNKNOWN`. The original independently replayed seeds therefore remain
the best verified schedules. Both time to a newly verified schedule
and time to the 0.1% global gap are unobserved in these runs. The evidence
identifies two separate problems for the next experiment. The master
needs stronger certificate propagation, and its daily choices need
more flexible minute repair. Extending the same configuration would
repeat a search that improved relaxed candidates without moving the
verified gap over the observed budget.

[Full makespan run](../results/2026-12-10_195848_868192_daily_Structure-Data-v1_makespan/summary.json)
and [full cost run](../results/2026-12-10_202621_916678_daily_Structure-Data-v1_cost/summary.json).

### Model size in the completed full runs

| Phase | Boolean variables before / after presolve | Other integer variables before / after | Constraints before / after |
|---|---:|---:|---:|
| Daily makespan | 23,796 / 21,990 | 48,189 / 40,838 | 78,700 / 70,903 |
| Daily cost | 58,500 / 57,018 | 102,021 / 95,774 | 176,913 / 174,361 |
| Strict minute makespan | 66,013 / 63,003 | 143,190 / 111,265 | 313,467 / 269,610 |
| Strict minute cost | 66,619 / 63,372 | 142,774 / 113,345 | 313,619 / 270,498 |
| Minute repair, makespan | 47,238 / 60,738 | 157,398 / 142,153 | 308,175 / 337,201 |
| Minute repair, cost | 47,267 / 88,368 | 157,366 / 142,666 | 308,221 / 393,750 |
| Earlier full minute makespan capped at 16,802 | 54,329 / 103,568 | 197,734 / 181,470 | 366,005 / 491,582 |

The initial daily makespan constraints comprise 75,272 linear, 3,427
maximum/minimum and one division. The initial daily cost constraints
comprise 169,729 linear, 7,183 maximum/minimum and one division. The
earlier full minute makespan model includes 12,534 intervals, 30
cumulatives and two no-overlap constraints. The counts describe the named
model and scope. The makespan cap limits its daily build to 12 days.
The unrestricted cost run uses the workbook's 24 days. Presolve can
create Boolean literals and clauses alongside its reductions.

## December 10 daily planning results

The daily master counts plate cuts, cohort work and consolidated route
loads. It retains same-day flow, staffing and equipment workload budgets,
slice-level precedence and midnight stocks. Strict reconstruction and
widened repair both solve the full minute constraints. Independent replay
recomputes stock and resource histories and the objective values. The
analytical floors, daily solver bound and optional unrestricted minute
bound have global scope within the selected horizon or deadline.

The 14-test regression suite checks same-day warehouse forwarding,
direct transport, comparison against exact one- and two-installation
optima, and a strict reconstruction with a midnight warehouse arrival
and overnight assembly in progress. With the four-installation workbook,
the daily makespan optimum was 541 minutes. Strict reconstruction gave
578 and repair gave 553 minutes, which unrestricted minute search proved
optimal. The run first verified a schedule after 0.53 seconds and
certified its target gap after 5.01 seconds. The daily cost bound and
strict reconstruction both reached 88 synthetic currency units in
0.57 seconds from launch. See the [small makespan run](../results/2026-12-10_194855_887188_daily_dummy_scale_M2_P4_L2_makespan/summary.json)
and [small cost run](../results/2026-12-10_194900_916398_daily_dummy_scale_M2_P4_L2_cost/summary.json).

| 432-module objective | Master size (variables / constraints) | Relaxed candidate | Verified upper bound | Global lower bound | Gap |
|---|---:|---:|---:|---:|---:|
| Makespan | 71,985 / 78,700 | 16,530 min | 16,802 min | 8,000 min | 52.39% |
| Cost | 160,521 / 176,913 | 1,583,122,596.952 Toman | 1,913,955,000 Toman | 856,490,000 Toman | 55.25% |

The matched smoke used four workers, seed 0, OR-Tools 9.15.6755 and
budgets of 25 seconds for the master and five seconds for strict
reconstruction. Both masters found daily plans. Both minute calls
ended `UNKNOWN` and the verified seeds supplied the upper bounds.
First verified schedules arrived at 0.25 seconds for makespan and
1.57 seconds for cost. There was no new verified schedule or time to
the 0.1% target. A prior 18-second smoke with default probing stopped
in presolve for both objectives. A 24-second run with probing disabled
reached search for makespan. With probing disabled and one presolve
iteration both objectives produced plans. The budgets changed along
with presolve settings, so these are diagnostic runs. The cost-first
process reached a cumulative peak resident set of 1.81 GiB. See the
[makespan smoke](../results/2026-12-10_195040_633857_daily_Structure-Data-v1_makespan/summary.json)
and [cost smoke](../results/2026-12-10_194953_100323_daily_Structure-Data-v1_cost/summary.json).

Launch either full objective from `notebooks/07_daily_benchmark.ipynb`.
Its initial target is 0.1% and its daily certification budget is 1,200
solver seconds. The 24-day cost run has no makespan cap by default.
The makespan run uses the verified seed finish as a safe cap. The smoke
shows the pipeline operates at full size and that near-optimality is
still an open question. No case-study Pareto point is certified.

A separate full-size fixed replay projected the 12-day witness into
the daily keys, imposed the strict reconstruction constraints and
fixed the saved minute decisions. It independently verified the original
16,802-minute finish and cost in 3.07 solver seconds with one worker.
This tests that the strict path preserves the known executable plan.
[Fixed-projection replay](../results/2026-12-10_195435_227828_daily_432_fixed_projection/summary.json)

## December 10 deadline and scalability results

The 28-installation diagnostic has two slices, 20 plate types and 112
required cuts. Cutting requires at least 538 line-minutes against 1,620
on day one. Welding requires 2,112 person-minutes against 9,720. The
ordered assembly levels require at least 332 working minutes within the
600-minute shift. Peak storage, kit releases, truck returns and level
precedence are verified by the executable timetable. Grouping large modules
into the same initial truckload made that fixed candidate infeasible.
Prioritizing early installation kits and using contiguous manifests
produced a verified 1,030-minute finish (17:10 on day one). In a 25-second
warmed and capped unrestricted makespan run, the incumbent stayed at
1,030 and the valid floor rose from 902 to 935 minutes (9.22% gap). A
separate one-day cost run verified 158,444,000 Toman at minute 1,080,
with a 114,758,000 Toman bound (27.57% gap).

The 432-module case with synthetic operating inputs cannot finish in
one day. Its 1,728 cuts and 237 required plate types need at least 7,556
line-minutes including setups against 1,620 available. Welding, outbound
truck dispatches and ordered assembly independently fail day-one capacity.
The ordered levels alone need at least 2,734 assembly working minutes.
At least 51 factory loads are required by the 5 m3 buffer, with an
optimistic combined day-one fleet limit of 30.

The installation-priority construction in `notebooks/06_priority_packing.ipynb`
verified two consecutive levels per day over 12 days. It finished at
minute 16,802 (day 12 at 16:02) and cost 2,010,190,000 Toman. The completion
time is 48.03% below the December 9 best verified schedule of 32,332 minutes.
The unrestricted makespan run capped at the incumbent built 252,063
variables and 366,005 constraints. It replayed the hint and returned
the same completion at a global lower bound of 8,000 minutes (52.39% gap).
It spent 114.71 solver seconds with a 100-second setting and four workers.
The new unconditional analytic cost floor is 856,490,000 Toman. The
100-second unrestricted cost run verified the hint during fixed replay
but ended `UNKNOWN` during subsequent presolve. The 2,010,190,000 Toman
schedule remains a verified upper bound independently of that status.
With completion capped at 16,802 minutes, the cost run reached search
and returned the same cost after 122.13 solver seconds, against a
deadline-specific floor of 860,490,000 Toman (57.19% gap). A separate
cost-oriented construction with eight core welders and nine core
assemblers verified a 17-day schedule at 1,913,955,000 Toman. These two
verified alternatives show an observed time–cost trade-off. The slower
witness uses 34 temporary welder-days and 36 temporary assembler-days,
compared with 66 and 72 respectively for the faster schedule. Its 101
site deliveries include five direct trips, compared with 44 direct trips
out of 107 site deliveries for the faster schedule. The unconditional
cost floor and the cheaper witness imply a 55.25% remaining cost gap.
The cheaper witness also replayed through the unrestricted encoding with
its decisions fixed. A separate construction with ten core staff per
pool yielded an 18-day, 1,999,995,000 Toman witness dominated by the
17-day witness. A cost-oriented construction with 12 core staff per pool
verified an intermediate 16-day schedule at minute 22,678 and a cost of
1,977,680,000 Toman.

The construction and global runs establish feasible solutions and stronger
bounds. The gaps still preclude a near-optimality claim for the case study.
These results supplied the seeds and floor comparison for the daily pilot.

## December 9 comparison baseline

The December 9
formulation describes the compact CP-SAT encoding of the reviewed model.

- `formulation/main.tex` and `formulation/main.pdf` hold the deterministic
  two-objective model with individual equation labels, index ranges,
  and explanations. The formulation describes storage intervals and
  their midnight charges.
- The previous PDF and its markup are preserved as `formulation/main-annotated.pdf`.
  The [formulation review log](FORMULATION_REVIEW_LOG.md) records the applied
  changes. Identical repeated slices now share one ordered level set, with
  assembly timing tracked per slice.
- Interchangeable plate copies and modules are matched to cuts, kits and
  trip manifests. Dedicated route pools bound consolidated trips through
  empty return. The first site delivery defines site start. One placement
  interval reserves the chosen crane at the start of assembly. Factory
  loading and site unloading fit regular shifts, and trip volume has an
  upper bound with a nonempty load requirement.
- MiKTeX compiled the specification with package installation and shell
  escape disabled. The PDF pages were rendered and inspected. The installed
  longtable can emit an ignored infinite-glue warning when splitting tables.

- The Python pipeline loads the structural workbook and two parameter
  workbooks, builds each objective separately, and independently checks
  extracted schedules. Each output folder contains solver and application
  logs, input and notebook snapshots, results tables, and plots.
- The case-study parameter workbooks contain synthetic Toman inputs to test
  the real 432-module structure. The test uses sequential slices, crane
  placement on levels 3–11, and optional warehouse routing. It uses fixed
  project days per level, cut sequences and load membership. Capacity
  checks use minute-level occupancy by plate and module.
- On the small workbook, cost minimization proved a cost of 88 synthetic
  currency units (completion at minute 599). The best completion-time run
  verified a 553-minute schedule with a lower bound of 547 minutes. The
  solver reached the time limit before proving the makespan optimum.
- Both real-structure test runs returned independently verified schedules
  for all 432 modules. The cost run found 2,217,890,000 Toman at minute
  34,080. The makespan run found 33,932 minutes at 3,136,790,000 Toman,
  with a 33,911-minute lower bound. Both reached their search limits.
  The cost schedule used the warehouse for 60 bundles and the direct
  route for four. The makespan schedule sent all 64 bundles directly.
  Bounds apply to the restricted case-study test.
- The first full case-study runs used 1,800-second limits, four CP-SAT
  workers and a 0.01% relative gap target. Neither unhinted solve found
  an incumbent. The final lower bounds were 246,592,000 Toman for cost
  and 2,189 minutes for makespan. The logs are in the December 9
  01:04 and 01:38 run folders.
- The compact full model built and validated on the laptop with 366,885
  variables and 544,929 constraints and about 410 MiB peak process memory.
  The small full-model runs proved both objectives independently: cost 88
  synthetic units and makespan 553 minutes. Both schedules passed replay.
- Both earlier restricted schedules were reproduced by fixing their
  operational decisions in the full CP-SAT model. Independent replay of
  the resulting schedules confirmed both objective values. The full
  notebook now uses these verified starting schedules and reports
  warm-start completion, search start and first incumbent separately.
- The model adds calendar-aware assembly and unavoidable-cost lower
  bounds plus daily labour workload constraints. Before work-window pruning,
  the full instance built with 366,885 variables and 544,979 constraints.
- A four-worker full makespan pilot returned a verified 33,932-minute
  schedule and a 6,490-minute lower bound. Its first incumbent arrived at
  116.73 solver seconds. The 180-second setting yielded 301.27 seconds
  of solver wall time and sampled peak process RSS of 2,967 MiB.
  The eight-worker repeat accepted the same hint but the process exited
  during search without a final response. Available system memory was
  about 389 MiB around the exit. The cause of the process exit was not
  established. The laptop configuration remains at four workers.
- The four-worker cost pilot with CP-model probing disabled accepted the
  starting schedule after 57.70 solver seconds. At 146.35 seconds,
  CP-SAT's graph-constraint neighborhood improved cost from 2,217,890,000
  to 2,215,340,000 Toman at the same 34,080-minute makespan. The returned
  schedule passed independent verification. The lower bound was
  506,608,000 Toman and the exact gap remained open. Solver wall time
  was 204.48 seconds for the 180-second setting and sampled peak
  process RSS was 4,111 MiB. The eight-worker cost run was skipped
  following the eight-worker makespan process exit.
- A separate fixed replay reproduced the improved cost incumbent in the
  full encoding. The cost notebook uses that run when available and falls
  back to the original verified cost schedule. The cost pilot is one
  experiment with probing disabled and does not isolate probing's effect
  from the other differences against the unhinted baseline.
- The full encoding now applies work windows before creating daily welding
  and assembly segments. The case study uses 18,468 work segments,
  down from 20,736. It builds with 346,473 variables and 478,559 constraints,
  and its analytical completion lower bound rises from 6,490 to 6,580
  minutes. Both restricted warm starts replayed at their original costs
  and completion times through the tightened full encoding.
- In the matched four-worker cost pilot at 21:52 on December 9,
  the first incumbent arrived at 65.99 solver seconds. The run returned
  the original 2,217,890,000 Toman seed and a 506,608,000 Toman lower bound
  after 189.19 solver seconds. The earlier pilot with the same seed and
  settings reached 2,215,340,000 Toman after 204.48 solver seconds. The
  work windows produce a smaller encoding and a stronger analytical
  makespan bound. Cost-search performance remains uncertain. The
  improved 2,215,340,000 Toman schedule also replayed through the
  tightened encoding and remains the notebook's preferred cost hint.
- The subsequent 1,800-second full makespan solve accepted the hint at
  103.18 seconds and returned the same 33,932-minute makespan and
  6,580-minute bound. Actual solver wall time was 2,083.15 seconds.
- The diagnostic notebook for assembly-only makespan retains assembly
  staff, cranes, shifts and installation precedence. The first relaxation
  pilot built with 12,267 variables and improved its packed 10,685-minute
  assembly seed to a verified 9,645 minutes. Its lower bound stayed at
  6,580 minutes. This assembly schedule assumes optimistic releases.
- With the crane-launch workload bound, the assembly diagnostic has
  11,835 variables and 18,207 constraints. The four-worker 180-second
  pilot returned a verified 9,625-minute assembly witness and a
  6,664-minute lower bound. This raises the transferable full makespan
  floor by 84 minutes. The full encoding now derives and uses this
  analytical bound directly. It builds with 345,555 variables,
  477,437 constraints and 18,366 work segments. The verified full
  incumbents of 33,932 minutes and 2,215,340,000 Toman replayed
  through that encoding.
- A four-worker, 90-second neighborhood pilot reopened the timing of the
  last two slice-levels, 216 cuts and four exclusive trips around the verified
  makespan schedule. It improved completion from 33,932 to 32,332
  minutes and synthetic cost from 3,037,340,000 to approximately
  2,941,571,564 Toman. The complete schedule passed independent
  verification. Its 32,258-minute lower bound is local to the
  neighborhood. The new notebook defaults to this result as the seed
  for a four-level trial when its verification record is present.
