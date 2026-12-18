# Experiment 1C.4

## Question

Does the 14-installation projection preserve overnight inventory, unfinished work and holding charges?

## Interpretation

**Pass.** The [archived minute schedule](../2026-12-10_181014_739132_M14_one_slice_cost/summary.json)
was a feasible warm-started solution with historical synthetic tariffs.
Fresh [replay](replay.json) passed against its hashed workbook snapshots.
All 3,879 daily decisions matched after fixing them by equality. Finish
was Day 4 at 14:43, minute 5,203 from midnight or 4,723 minutes after
opening. This includes nights.

All [2,232 balances](balances.csv) matched across the 24-day workbook
horizon. Of these, 67 were positive. Most comparisons were zeros because
the schedule finished on Day 4. The volumes below are in m³, rounded to
four decimals using 0.5 mm³ per raw unit. Comparisons used exact integers.

| Midnight after | Factory | Warehouse | Site | Unfinished assemblies |
|---|---:|---:|---:|---:|
| Day 1 | 1.8932 | 0.6854 | 0.2523 | 0 |
| Day 2 | 0.7394 | 0.4692 | 0.2885 | 1 |
| Day 3 | 3.7185 | 0.4692 | 0.2885 | 1 |
| Day 4 onward | 0 | 0 | 0 | 0 |

S1-M4 started on Day 2 with two assemblers and resumed on Day 4 with
three. At both intervening midnights it occupied site space as unfinished
work. All nine positive location-night volumes matched. Holding charges
were 211,883.643756 Toman in both representations.

| Toman | Minute replay | Fixed daily projection |
|---|---:|---:|
| Line activation | 15,000,000 | 5,000,000 |
| Line operation | 13,248,000 | 11,840,000 |
| All remaining charges | 94,721,883.643756 | 94,721,883.643756 |
| Total | 122,969,883.643756 | 111,561,883.643756 |

The minute schedule used three lines for 414 operating minutes in total.
Daily quantities permit one line and 370 minutes. Two line charges and
44 minutes at 32,000 Toman explain the whole difference of 11,408,000.
No executable one-line schedule was established. Both restricted solver
bounds equal 111,561,883.643756 Toman. The zero solver gap applies only
to the fixed projection. [Summary](summary.json) records one worker,
seed 0 and 0.158 seconds of the 30-second solve budget.

## Decision

Keep this case for overnight regression. Global cost optimality remains
open. This case did not exercise unfinished welding, truck returns across
midnight or cutting setup carryover. Investigate whether one line can
supply the required kits on time before treating consolidation as feasible.
