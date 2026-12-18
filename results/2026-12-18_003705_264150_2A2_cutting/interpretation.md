# Experiment 2A.2

## Question

What is the minimum cutting cost with the verified minimum line count?

## Interpretation

Replay passed with 2 lines, 372 operating minutes and cutting cost 21904000.000000 Toman. Project cost was 116625883.643756 Toman. Finish stayed at Day 4, 14:43 (minute 5,203 from midnight, 4,723 minutes after opening). All downstream records and midnight stock matched.

**Restricted optimum proved.** The first feasible two-line arrangement
had 30 changeovers. Here we sorted whole plate-type batches by their
earliest required weld start and assigned each to the first available
line. The [constructed candidate](hint.json) passed [independent replay](hint_replay.json)
before solving. The partial hint specified 224 slot values. CP-SAT's
[first solution](solver.log) matched all 56 cuts exactly and attained
the analytical floor in 1.483 seconds. CP-SAT certified the candidate
without improving it. No cuts were fixed to the hint.

Each line cuts 28 plates in ten batches with one setup and nine changes,
08:00–11:06 on Day 1. The combined 372 minutes are 186 per line.
The two-line floor follows from 56 × 3 + 2 × 12 + 18 × 10 = 372 minutes.
Twenty distinct types across two initially unprepared lines require at
least 18 changes. At 32,000 per minute plus two 5,000,000 activations,
the lower and verified upper bounds are 21,904,000 Toman, a 0% cutting
cost gap. One line fails the [10:16 deadline](deadlines.json). Three
lines cost at least 26,968,000 by the same calculation with three setups
and 17 changes. This rules out a cheaper three-line alternative too.

| Toman | Original | Final | Saving |
|---|---:|---:|---:|
| Activation | 15,000,000 | 10,000,000 | 5,000,000 |
| Operation | 13,248,000 | 11,904,000 | 1,344,000 |
| Other costs | 94,721,883.643756 | 94,721,883.643756 | 0 |
| Total | 122,969,883.643756 | 116,625,883.643756 | 6,344,000 |

The earlier fixed daily estimate was 16,840,000 for cutting. Of the
11,408,000 discrepancy, 6,344,000 was recoverable and 5,064,000 was
unavoidable under these commitments. This split is specific to this
14-installation schedule and its historical tariffs.

[Summary](summary.json) and [cut records](tables/cuts.csv) use the archived
14-installation inputs. One worker, seed 0, 30 seconds allowed.

## Decision

Retain the new verified project upper bound for these inputs. The cost proof depends on Day 1 cutting and fixed downstream commitments. Do not impose two lines globally when welding starts are free.
