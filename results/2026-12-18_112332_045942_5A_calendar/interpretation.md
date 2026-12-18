## Question

Can the final module reach site before receiving closes, and does the
calendar force more workers? One deterministic screen, no solver.

## Interpretation

Minutes from midnight. Factory opening is minute 480. Bounds on the
last arrival allow uninterrupted operations and instantaneous transfers.

| Installations | Last cut floor | Arrival via last cut | Arrival via one welder workload | Joint floor with full staff | Closing |
|---|---|---|---|---|---|
| 4 | 517 | 536 | 554 | 536 | 600 |
| 6 | 533 | 552 | 578 | 552 | 600 |
| 8 | 551 | 570 | 602 | 570 | 600 |
| 10 | 568 | 587 | 626 | 587 | 600 |
| 12 | 585 | 604 | 650 | 604 | 600 |
| 14 | 603 | 622 | 674 | 622 | 600 |

One line needs one setup and at least one change per additional type.
Every last plate must still be welded and delivered. Separately all
welding effort must fit between the earliest possible kit and the latest
possible loading. Use the fastest route for both bounds. The larger
bound applies. Exceeding closing proves infeasibility. Passing the test
does not prove feasibility. No larger cost search was launched.

For the eight-installation control the single welder bound misses closing.
One core and one temporary welder are necessary. The cost floor already
includes one core in each pool. Add 22.000000000 for welding.
Earliest possible arrival is 512. Even with instant
supply afterwards a single assembler needs overtime. Add the cheaper of
that overtime and the extra worker, 8.000000000. Replaying
the makespan schedule gives a cheaper incumbent than the cost search.
Full one-day cost interval 176.000000000 to 249.000000000 workbook
units, gap 29.32% of the upper bound. See summary.json and
manifest.json for inputs and resource measurements.

## Decision

Retain the stronger bounds. Keep the one-day failures as infeasibility
controls. Resolve the planning horizon before comparing longer schedules.
