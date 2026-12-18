# Experiment 2B

## Question

Can one cutting line serve the same trucks if Day 1 welding is retimed
with the same two workers, and what is the least cutting cost?

## Interpretation

One line sufficed. The [2A.2 control](../2026-12-18_003705_264150_2A2_cutting/interpretation.md)
fixed weld starts. Here the same two Day 1 welders worked together on
each module in sequence. All cuts stayed on Day 1. The eight Day 1 welds
changed. Later work, staffing, cargo, trips, placements, crane contracts
and midnight inventory matched the control. Peak factory storage was
3.71846 of 5 cubic metres. [Independent replay](verification.json) passed.

### Why four extra changeovers are unavoidable on one line

FW-1 loads at 11:28 on Day 1. Each of its three modules needs 72
person-minutes of welding after the full kit is ready. With two workers,
even the last kit must be ready by 10:52, 172 minutes after opening.

| Module | Kit ready | Weld with two workers |
|---|---|---|
| S1-M2 | 09:09 | 09:09–09:45 |
| S1-M9 | 09:51 | 09:51–10:27 |
| S1-M3 | 10:52 | 10:52–11:28 |

The truck needs 12 plates of 11 types. Visiting all 11 takes at least
12 setup minutes and 10 changes of 10 minutes. That leaves 60 minutes
for at most 20 plates. Across the whole project those types account for
30 plates, so at least ten copies must wait. Each type has at most three
copies and at least one is needed early. At most two can wait per type.
At least five types therefore need cuts on both sides of the deadline.
Only one can continue uninterrupted across it. At least four must return.

The [cut sequence](tables/cuts.csv) continues P-14 and returns to P-1,
P-3, P-12 and P-9. It runs from 08:00 to 14:50, all in regular time.
With 20 types this requires 19 + 4 changes. The lower bound is attained.

- 56 × 3 + 12 + 23 × 10 = 410 operating minutes.
- 5,000,000 + 410 × 32,000 = 18,120,000 Toman.
- The two- and three-line workload floors are 21,904,000 and 26,968,000.
  These use one setup per line and at least 20 minus the line count changes.

Both restricted cutting bounds equal 18,120,000 Toman, a 0% gap.
Other costs stayed at 94,721,883.643756. Project cost fell from
116,625,883.643756 to 112,841,883.643756 Toman. Completion remained
Day 4 at 14:43, minute 5,203 from Day 1 midnight or 4,723 minutes
after opening. The 1,280,000 above the daily cutting estimate of
16,840,000 pays for exactly four returns under these commitments.

The [notebook](19_experiment_2B.ipynb) uses a hand-designed sequence for
the archived 14-installation instance and historical tariffs. No CP-SAT
search or hint was needed. The 30-second fallback was unused. Replay
and construction took 0.186 s excluding imports, with 109.8 MiB peak
process working set. See [summary](summary.json) for hashes and settings.

## Decision

Keep the improved project upper bound. The first load has zero buffer.
The proof depends on its time, cargo, two welders and Day 1 cutting.
Global cost remains open. Test flexibility in dispatch before carrying
this lower bound to any broader problem.
