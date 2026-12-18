# From a verified schedule to a proof of quality

## Active roadmap from 18 December 2026

The researcher authorized as many days as needed for verification.
Preserve the one-day controls. Test actual overnight schedules and match
every bound to its horizon. Extend copied horizons without changing
operating rules or overwriting the workbooks. Use a duration cost floor
to decide when longer finishes can no longer help. See the
[multi-day results and remaining objectives](MULTIDAY_VERIFICATION.md).

Use this order in future sessions. The researcher authorized sequential
execution through case-study readiness. Continue without per-run approvals
or chat reports unless a material decision needs the researcher. Save
the question, control, physical meaning, budget, success and failure rules
before each test and the interpretation and decision afterward. Keep
synthetic methods data-driven. Never tune to a particular synthetic ID,
sequence or known answer. Reuse verified runs with matching assumptions.
The 12–14 groups are an estimate. Diagnose the first failed proof before
scaling that objective. A server rental or external upload needs separate
authorization.

| Stage | Decision and exit evidence |
|---|---|
| 1A–1C, 2A–2B | Done. Numerical projections and restricted cutting proofs only. |
| 2C | Reopen shipping times while holding installation, staffing and cargo. Test one batch per type by full replay. |
| 2D | Generalize construction across inputs. Retain only replayed improvements. |
| 2E | Derive cost bounds valid across alternative schedules. Distinguish conditional bounds. |
| 3A | Locate waiting and critical resource constraints. |
| 3B | Test coordinated consecutive days for earlier verified completion. |
| 3C | Prove stronger time floors or retain existing valid bounds. |
| 4A | Audit projection validity by constraint and objective. |
| 4B | Integrate accepted methods and reproduce reference optima. |
| 4C | Change encoding only for a measured bottleneck. |
| 5A | Verify 4, 6, 8, 10, 12 and 14 installations in order. |
| 5B | Verify 28 and multi-day controls. |
| 5C | Verify a multi-day bridge above 128 cuts. |
| 6A–6B | Measure resources and rehearse unattended saving and recovery. |
| 7A–7E | Reviewed 432 makespan, cost, deadline frontier, larger synthetic validation and sensitivity after readiness. |

Use the detailed controls and stop rules below within these stages.

## Original investigation of 17 December 2026

**Start with one question. Can tomorrow's first installation be supplied
today, so a crew can start at 08:00 and finish the project a day earlier?**
First check the answer on a small instance with a known optimum. Keep the
minute rules fixed. For cost, the first decision to reopen is cutting.

## What we have already established

I matched the SHA-256 hashes of the three current input workbooks to the
saved reviewed runs. Use the real structure, sequential slices and
[review operating inputs](../data/parameters/review/README.md) as the
working case. Productivity and tariffs still need engineering validation.
Keep the [earlier 12-day scenario](CASE_STUDY_SOLUTION.md) separate.
The December 9 runs are historical comparisons. Neither gives a starting
bound for the reviewed scenario.

| Question | Saved lower bound | Saved executable schedule | Remaining gap |
|---|---:|---:|---:|
| Earliest completion, workbook horizon 40 days | Day 17 | Day 36 at 16:51 | 19 days, 52.78% |
| Minimum cost, extended horizon 50 days | 1,198,818,000 Toman | 3,038,880,789.259344 Toman, day 37 | 60.55% |

The [day-36 replay](../results/2026-12-11_191653_342357_daily_Structure-Data-v1_makespan/plans/minute_seed_repair/verification.json)
costs 3,200,650,178.010324 Toman. The [day-37 run](../results/2026-12-11_185542_229252_daily_Structure-Data-v1_cost/summary.json)
saved about 161.77 million Toman relative to that schedule. This is a
comparison of two feasible choices. Neither has been proved nondominated.
The 50-day search permits cheaper later finishes. Label every cost result
by its deadline. Retain the 40-day workbook case and report 50 separately.

The [assembly certificate](../results/2026-12-11_211952_949196_compact_makespan_certificate/summary.json)
excludes minute 23,703 under the documented relaxation. Minute 23,704
is still on day 17. The end-of-day-17 check timed out. The reported
53.90% in earlier logs uses minutes. With days as the objective, a
one-day gap at 36 days is already 2.78%, so a 1% target requires an
exact day proof here. No cost tolerance has been adopted in this plan.

## What the schedules reveal

I grouped the saved [36-day tables](../results/2026-12-11_191653_342357_daily_Structure-Data-v1_makespan/plans/minute_seed_repair/tables)
and [37-day tables](../results/2026-12-11_185542_229252_daily_Structure-Data-v1_cost/plans/minute_seed_repair/tables)
by day, resource and cost category. These are observations from existing
replays. They do not isolate causal effects.

| Observation | 36 days | 37 days |
|---|---:|---:|
| Days with assembly starting at 08:00 | 3 | 33 |
| Mean first assembly start, approximately | 12:06 | 08:09 |
| Midnights with positive site stock | 3 | 36 |
| Cutting line-days paid | 108 | 111 |
| Cutting operating cost, million Toman | 708.288 | 708.288 |
| Temporary pay, million Toman | 307.7 | 159.2 |
| Holding, million Toman | 0.217 | 2.128 |

**Time.** The two schedules show a credible alternative to buying more
labour. Prepare tomorrow's first kits and deliver ahead where storage
allows. Positive site stock can include unfinished assemblies. It does
not guarantee a ready module of the right type or an available crane.
First establish why each morning is idle. The first day necessarily
awaits fabrication. The means include that day. Keep staffing, crane
availability and other inputs matched when testing the effect.

**Cost.** Day 37 spends 1,263.288 million Toman on lines alone, 41.6% of
the total. Its 1,728 cuts include three initial preparations and 1,123
changeovers across 237 types. The 111 paid line-days average 199.4
operating minutes and peak at 261 against 480 regular minutes. Total
daily cutting work ranges from 540 to 771 minutes. Two lines offer 960
regular minutes. Their ability to supply the right kits before loading
remains an open scheduling question.

The [analytical floor](../src/model.py) allows one preparation and 236
changes. It prices 8,759 minutes at 32,000 Toman plus 18 line-days and
119 overtime minutes, giving 375.048 million Toman. The difference of
888.240 million explains about 48.3% of the total cost gap in this
accounting. **That difference is not a savings forecast.** The floor
allows optimistic batching and ignores the resulting wait for complete
kits and congestion in the 5 m³ factory.

There are 1,126 distinct day and plate-type pairs, as many as the
observed runs of consecutive cuts including initial preparations.
Grouping the same dates into consecutive two-day blocks yields 796
block and type pairs. This suggests looking across dates. It does not
guarantee that 330 changes can be removed. A line can also retain a
setting over midnight.

## Why the current searches stall

1. **The search can protect the expensive decisions.**
   [Seed repair](../src/daily_reconstruction.py) fixes cut and trip
   times and manifests. It can improve payroll but cannot remove a
   paid cutting day. The [tail builder](../src/day_planning/deadline.py)
   requires empty stock and idle trucks at its boundary. Even its
   rerouting variant keeps cut order and kit matches. This excludes
   almost every internal midnight of the 37-day plan. Fixing 31 days
   also leaves very little opportunity to recover lost mornings.
2. **A daily plan can promise work too late to ship.** The reviewed cost
   planner reached about 2.102 billion Toman. Strict minute reconstruction
   proved that selected plan infeasible. The planner's lower bound
   remained 1.199 billion. The [28-module diagnostic](DAY_PLANNING_VALIDATION.md)
   found 224 and 136 person-minute shortfalls before loading. The
   subsequent final-day inequality removed those examples without
   delivering a new timetable. Keep it as a control. Avoid repeating
   generic checkpoint experiments.
3. **The full and daily searches are both large.** The [builder audit](MAKESPAN_MODEL_AUDIT.md)
   attributes 204,798 of 381,496 variables to work, 84,925 to cutting
   and 76,897 to transport. Daily cost still used 300,995 variables.
   [Work segments](../src/model.py) repeat by module and eligible day,
   including overtime pricing in time search. [Cuts](../src/cutting.py)
   switch representation above 128 pieces. A 112-cut success alone
   cannot validate performance of the larger permutation encoding.
   [Transport](../src/transport.py) also makes route and identity choices.
   These counts identify candidates for measurement, not proven causes.
4. **The reporting pipeline answers several questions with one label.**
   [R1–R2](../formulation/main.tex) specify days. The full and
   [daily](../src/daily.py) builders minimize minutes for makespan.
   A minute optimum also minimizes days, but proof can continue after
   the day is settled. [The benchmark](../src/daily_benchmark.py) uses
   minute gaps, accepts equal primary values as replacements, and
   records the first non-seed replay even if unchanged. A 16:51 cap
   excludes cheaper finishes later that day if reused for day-36 cost.
   Use the entire deadline day for cost. Separate imported, identical,
   newly distinct and improved schedules. Several late summaries still
   say RUNNING. Use completed replay files and logs, never infer a final
   solver status from those summaries. The current TeX is newer than
   the PDF. Reconcile pending edits before the next model release.
5. **Memory limits concurrency.** The i5-8250U has four physical cores,
   eight logical processors and 7.89 GiB visible RAM. About 1.13 GiB was
   free at inspection. The [earlier eight-worker process](PROJECT_STATUS.md)
   exited with about 389 MiB available. The cause is unconfirmed.
   A later two-worker tail replay succeeded where a four-worker attempt
   returned UNKNOWN. One pair cannot establish a speed ranking.
   Start with one worker for tiny proofs, two for larger diagnostics,
   and at most four on this laptop when memory permits. Run sequentially.
   Postpone hardware purchases until a matched run identifies memory
   or throughput as the limiting factor.

## Run order and decisions

These are proposed tests. Before each coding step, explain the question,
the single change, the expected observation and the decision if it fails.
Keep the accepted physical model frozen. Review any mathematical revision
first, then update code, TeX and compiled PDF together.

### 1. Establish a trustworthy small reference

**Completed document check.** The [existing two-module example](TWO_MODULE_PILOT.md)
explains why a daily plan may fail. With one truck and no overtime B unloads
at 15:50, leaving ten minutes of work and 35 for tomorrow. A second
truck or 35 minutes of permitted labour overtime allows day one. The
six saved comparisons agree with the reference. For exact day one,
the outcomes are infeasible, 98 with overtime, and 63 with two trucks.
All three exact day-two costs are 90 synthetic units. Finishing by day
two with two trucks still permits the cheaper day-one choice. Preserve
this distinction in the benchmark.
This fixture fixes fabrication and cannot validate free cutting decisions.

**First proposed solver test.** Use the four-installation M2 workbook with all decisions free.
Compare unrestricted minute optima, day conversion, and least cost by
deadline against hand calculation or enumeration on a tractable subset.
Use the old 553 minutes and 88 currency units only for the original
matching inputs. Check the reviewed tariffs separately. Confirm every
exact witness projects into the relaxed model and survives fixed replay.
Reject a bound above a known optimum. Check midnight, overnight crew
changes, placement, setup carryover, truck return, storage peaks and
the full final minute of assembly. A small regression pass complements
the mathematical projection proof.

### 2. Prove the method works on synthetic structures

Use one fixed workbook per step. Record actual installations after slice
expansion. Start with 4, 6, 8, 10, 12 and 14 installations, then 28
(M14, two slices), then a documented synthetic bridge above 128 cuts
with multiple days. Include a repeated-level case with five or more
plates on some modules. Use a matched stress variant when one day is
trivial. Preserve the existing standard and four-assembler 28-module
controls with known one- and two-day optima respectively.

For each size, find an executable schedule, prove the earliest day,
then minimize cost independently and under that earliest deadline.
Record the first size where either proof fails. Stop growing that
objective and diagnose it there. Proposed initial limits per objective
are 30 seconds through 14 installations, 120 seconds at 28 and 300
seconds at the bridge. A timeout is a diagnostic stop. Keep any proven
results from matching previous runs. Do not launch a grid of settings.

### 3. Improve the time upper bound on the first difficult instance

**[STANDARD]** Compare the existing construction with a two-day window
that can deliver tomorrow's first eligible modules today. Start with the
same staff and fleet. Preserve all occupied trucks, inventories, paid
commitments, unfinished effort, line settings, lifts and level progress.
First reproduce a known schedule through a nonempty midnight. If the
tail builder cannot do this, use the full minute model with decisions
outside the window fixed. Do not clear buffers to make the test work.

Measure ready modules at shift opening, first assembly start, idle
person-minutes by reason, last installation and replayed cost. Accept a
time improvement only if the finish day falls. If mornings improve but
the day does not, identify the final blocking resource before widening
the window. If stock is ready but placement is blocked, investigate crane
sequence and level completion next. If kits arrive late, reopen cutting
and loads together. A local failure cannot raise the global bound.

### 4. Improve the time lower bound independently

**[STANDARD]** Test feasibility through the end of the current lowest
possible day. Start with the existing assembly relaxation. If it stalls,
bound each sequential level separately using a compressed working
calendar, maximum staffing, optimistic supply and the actual crane
placement rule. Keep overnight flexibility optimistic. Prove each
level bound before summing nonoverlapping level spans. Compare with
the existing crew and crane ramp bounds in [work windows](../src/work_windows.py).
Never sum overlapping resources or parallel slices.

If assembly alone fits, incorporate necessary cumulative complete kits,
welding available before loading, truck returns and delivered quantities
at the binding level boundaries. Avoid fixing a single cargo assignment.
Retain a strengthening only with a valid projection argument, small
reference agreement and a better day bound or faster proof. A feasible
relaxation does not settle project feasibility. A proven infeasible
relaxation through day D raises the minimum to at least D+1.

### 5. Close cost from both sides

**[STANDARD]** First allow line assignment and sequence to change over
two adjacent days while retaining the downstream weld starts as kit
deadlines. Compare with fixed cuts. Keep all three lines available and
price their actual use. If fixed kit times prevent consolidation, reopen
weld starts and loading in that same window. Measure paid line-days,
changes, overtime, peak stock, late deliveries and total verified cost.
Reject apparent savings lost to storage, labour or trips.

For the lower bound, first break down the residual by cost category.
Test a relaxation that prices required type batches and line-days by
successive installation deadlines, allowing early stock and retained
settings. Charge a repeat setup only when unavoidable for every legal
inventory and line state. Couple staffing and crane days to the same
completion day. Compare the resulting floor with the existing workload
floor at the same deadline. Never price the seed's 1,123 switches as
mandatory. If no stronger valid floor emerges, retain the old one.

### 6. Scale only after the small proofs and bridge replay

On reviewed 432 inputs, reverify both saved schedules. First seek day 35
by changing decisions across earlier days. In the separate proof run
try to exclude day 17. If the endpoints stall, test an intermediate
deadline, initially day 26, only with a method that worked at the bridge.
Move the upper end only after replay and the lower end only after a
global proof. Never discard half the range on UNKNOWN. Stop when the
ends meet or report the remaining interval and limiting resource.

For cost, solve the workbook horizon and the separate 50-day comparison.
Then price successive achievable deadlines, starting from the earliest
verified day. Break equal-cost ties by earliest day. Record staffing,
line use, changes, route split, trips, crane days, overtime and holding.
Label points provisional until certified. A flat frontier is acceptable.
Finally repeat on a larger synthetic structure with more slices and
variable plate counts before sensitivity analysis.

## One record per decision

For every comparison save input hashes, code revision and local changes,
objective and units, deadline, restrictions, seed, worker count, solver
version and budgets. Record build, presolve, time to first new replay,
time to improvement, peak process and free system memory, final status,
verified upper bound, global lower bound, absolute and relative gap,
and one decision to keep, revise or stop. Use fresh processes for memory
comparisons. Count elapsed wall time as well as solver time. Compare
one change at a time with seed 0 and equal resources. Repeat promising
speed results with two additional seeds before adopting them.

If building dominates, test deferring tariff-only variables in time
search while retaining every physical overtime limit and pricing by
replay. If presolve dominates at the 128-cut transition, compare both
encodings on the same tractable instance. If search dominates, follow
the relevant upper- or lower-bound step above. Avoid unlimited runs,
coarser time or a solver migration without evidence from this sequence.

Use the [official CP-SAT status definitions](https://developers.google.com/optimization/cp/cp_solver).
UNKNOWN leaves the question open. Report relative gap as the difference
between the verified upper bound and valid lower bound divided by the
absolute upper bound for positive objectives. Without an executable
schedule, report the lower bound and leave the gap undefined. A proof
requires matching bounds in the chosen units or exclusion of every
better value. A tolerance stop alone is insufficient.
