# Experiment 1A.1 — Can CP-SAT find and prove the fastest schedule unaided?

## Question

Can unrestricted minute search find and certify the fastest finish without a supplied schedule?

## Interpretation

The clock starts at midnight. Work opens at 08:00 (480 minutes).
The lower bound of 542 means 09:02 or 62 minutes from opening.
The proven finish of 553 means 09:13 or 73 minutes from opening.
The table uses clock minutes. At the best schedule before proof the
11-minute gap was 1.99% of 553 or 15.07% of 73. Both close to zero.

**Pass.** Retain minute 553 as the exact reference for the four installations
in these [one-day verification inputs](inputs/normalized.json). The three
workbook hashes match the December 10 reference. No model changes were needed.
The earlier procedure included daily planning and repair. This run omits
both and establishes independent solution discovery. It is no speed comparison.

The [run settings](summary.json) show sequential slices, one worker, seed 0,
30 solver seconds, zero tolerances, no warm start, added deadline, fixed
neighborhood or assembly relaxation. All applicable decisions remained
free within the original model. The [notebook](notebook/12_experiment_1A1.ipynb)
uses the full minute solver. [Resources](resources.json) records the revision,
local changes and memory. Only makespan was optimized.

| Solver seconds | Best finish | Lower bound | Gap |
|---:|---:|---:|---:|
| 0.49 | 619 | 542 | 12.44% |
| 0.59 | 583 | 542 | 7.03% |
| 1.35 | 554 | 542 | 2.17% |
| 2.29 | 553 | 542 | 1.99% |
| 4.51 | 553 | 553 | 0% |

The [29 schedules](logs/progress.csv) comprise the first solution and
28 improvements. Only the final schedule was independently replayed.
The [bound recorder](logs/bounds.csv) uses elapsed time from its own clock
and records the final bound at 4.53 s. The solver reports 4.51 s.
The final 2.22 solver seconds excluded every earlier finish. A flat bound
alone would have missed that work. The initial 542 is the full model's
analytical floor. The earlier daily relaxation gave 541.

The [solver log](logs/solver.log) reports 678 variables and 1,019 constraints
before presolve, 609 and 1,048 afterwards (summing constraint classes).
Rewriting can increase the number of constraints. Building took 0.068 s,
presolve and startup about 0.43 s, search 97,680 branches and 13,823 conflicts.
The run including verification and plots took 8.82 s excluding imports.
Process peak working set was 170.9 MiB including plotting. Available system
memory was 1.29 GiB before and 1.22 GiB after.

## Physical check

[Sixteen cuts](tables/cuts.csv) ran from 08:00 to 08:42 on L1.
The [work records](tables/work.csv), [trip times](tables/trips.csv) and
[cargo by type](tables/cargo.csv) give the following sequence.

| Installation | Weld | Site unload complete | Assembly |
|---|---|---|---|
| S1-M1 | 08:19–08:25 | 08:38 direct | 08:38–08:44 |
| S1-M2 | 08:25–08:31 | 08:55 via warehouse | 08:55–09:01 |
| S2-M1 | 08:34–08:40 | 09:01 direct | 09:01–09:07 |
| S2-M2 | 08:42–08:48 | 09:01 direct | 09:07–09:13 |

The first direct truck returned at 08:48, when the last weld ended.
The two remaining modules travelled together. The 11-minute assembly wait
from 08:44 to 08:55 is visible in this schedule. Its duration happens to
match the gap to the initial analytical floor. This does not establish
that every optimal schedule must incur that wait.

[Independent replay](verification.json) passed with no errors. The one-day
horizon implies every feasible solution finishes on Day 1. Only the minute
objective distinguished these schedules. This result establishes neither
multi-day performance nor minimum cost.

## Decision

Keep the 09:13 finish as the exact reference. Proceed to independent
cost optimization with the same inputs and no extra deadline.
