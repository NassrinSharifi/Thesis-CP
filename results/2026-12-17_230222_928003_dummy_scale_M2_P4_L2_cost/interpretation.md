# Experiment 1A.2 — Minimum cost for four installations

## Question

Can unrestricted CP-SAT find a physically executable schedule and prove
the historical minimum of 88 synthetic currency units without being given
a schedule or a target cost cutoff?

Only the objective changed from [1A.1](../2026-12-17_223047_090461_dummy_scale_M2_P4_L2_makespan/interpretation.md).
The three [input hashes and run settings](summary.json) match the verification
case. Sequential slices, one worker, seed 0, a 30-second solver budget and
zero gap tolerances were retained. No hint, fixed schedule, daily planner,
repair or extra deadline was used. The model computes its own analytical
floor from the inputs. The cost unit in the raw logs is one billionth of
a synthetic currency unit.

## Interpretation

**OPTIMAL.** The global lower bound stayed at 88. The first schedule
cost 235 at 0.372 s (62.55% gap). After 14 improvements the solver reached
88 at 1.011 s. It finished at 1.015 s with both bounds equal, absolute
gap 0 and relative gap 0%. The [final schedule passed replay](verification.json).
See [solutions](logs/progress.csv) and [bounds](logs/bounds.csv).

The cheapest schedule found finishes on Day 1 at 09:56 (minute 596 from
midnight, 116 minutes after opening at 08:00). The earlier time run finished
at 09:13, 73 minutes after opening. Both meet the same one-day horizon.

| Synthetic currency units | 1A.1 schedule | 1A.2 schedule | Difference saved |
|---|---:|---:|---:|
| Labour | 64 | 20 | 44 |
| Transport | 44 | 18 | 26 |
| Cutting including daily charge | 44 | 39 | 5 |
| Crane | 11 | 11 | 0 |
| Holding | 0 | 0 | 0 |
| Total | 163 | 88 | 75 |

The [costs](tables/costs.csv) also give a hand check on the lower bound.

- One core welder and one core assembler each cost 2 to hire and 8 for
  the day. Each is cheaper than a temporary worker. Both trades are required.
- The load totals 1.66 m³. A truck holds 0.90 m³. Two direct trips at 9 each
  attain the minimum. Each carries 0.83 m³. No warehouse leg is needed.
- Sixteen cuts at two minutes, one two-minute setup and three one-minute
  changes require at least 37 operating minutes. Grouping all four plate
  types into consecutive batches achieves 37. The line-day charge adds 2.
- The crane costs 2 to contract, 3 for the day and 6 for two required lifts.

The solver showed these minimum charges can coexist. Cutting ends at
08:37. [Welding](tables/work.csv) runs 08:31–09:19. The two [deliveries](tables/trips.csv)
finish unloading at 09:08 and 09:32. One assembler works continuously
from 09:08 to 09:56. No overtime or overnight holding is needed.

The 75-unit difference compares two specific schedules. The time run did
not minimize cost among 09:13 finishes. The cost run did not minimize
finish time among 88-unit schedules. No necessary 43-minute delay follows.

The [log](logs/solver.log) reports 678 variables before presolve and 633
afterwards, 21,494 branches and 3,560 conflicts. Build took 0.041 s,
search began at 0.31 s and the run including replay and plots took 5.21 s
excluding imports. [Resources](resources.json) records revision, local
changes, peak process working set of 170.6 MiB and available system
memory of 1.55 GiB before and 1.50 GiB after.

## Decision

Keep 88 as the exact cost reference for these verification inputs.
This schedule also certifies the earliest day and least cost together
because the horizon is one day. Skip an identical Day 1 deadline solve.
Multi-day tradeoffs remain open. Stop after 1A.2 for review.
