## Question

Can longer completion times improve cost? Recheck stored minute schedules
and midnight stock. Bound the minimum number of loads using available
site storage and installation order before comparing labour floors.

## Interpretation

Replayed 24 saved schedules and matched 165 midnight balances.

For 4 installations the [best replay](../2026-12-18_114414_153507_5A_4x2d/interpretation.md)
costs 88.000000000. Minimum site loads 2, factory volume floor
2 loads. Cost floors for finishing on or after days 2–5
are 104.000000000, 112.000000000, 112.000000000, 112.000000000. First excluded day in this screen
is 2 (None means inconclusive).

For 6 installations the [best replay](../2026-12-18_114406_935204_5A_6x2d_carry/interpretation.md)
costs 129.210000000. Minimum site loads 3, factory volume floor
3 loads. Cost floors for finishing on or after days 2–5
are 129.000000000, 137.000000000, 137.000000000, 137.000000000. First excluded day in this screen
is 3 (None means inconclusive).

For 8 installations the [best replay](../2026-12-18_112943_950860_5A_8x2d/interpretation.md)
costs 162.705253333. Minimum site loads 4, factory volume floor
4 loads. Cost floors for finishing on or after days 2–5
are 162.000000000, 170.000000000, 170.000000000, 170.000000000. First excluded day in this screen
is 3 (None means inconclusive).

For 10 installations the [best replay](../2026-12-18_113557_371151_5A_10x2d_carry/interpretation.md)
costs 189.803100000. Minimum site loads 5, factory volume floor
5 loads. Cost floors for finishing on or after days 2–5
are 188.000000000, 196.000000000, 196.000000000, 196.000000000. First excluded day in this screen
is 3 (None means inconclusive).

For 12 installations the [best replay](../2026-12-18_114014_828844_5A_12x2d_advance/interpretation.md)
costs 229.699942857. Minimum site loads 6, factory volume floor
6 loads. Cost floors for finishing on or after days 2–5
are 220.000000000, 236.000000000, 252.000000000, 268.000000000. First excluded day in this screen
is 3 (None means inconclusive).

For 14 installations the [best replay](../2026-12-18_114050_266100_5A_14x3d_balance/interpretation.md)
costs 279.160133333. Minimum site loads 8, factory volume floor
7 loads. Cost floors for finishing on or after days 2–5
are 258.000000000, 274.000000000, 290.000000000, 306.000000000. First excluded day in this screen
is 4 (None means inconclusive).

For each delivered type-count vector, remove every unit that could
already be installed respecting level precedence. Ignore time and
resources. Each next manifest must fit the remaining site space and
truck. Recursion minimizes the number of deliveries. Simultaneous
arrivals can be serialized in this optimistic calculation. Direct
deliveries serve both legs. Minimize fares allowing independent
residual leg counts. Equipment floors charge minimum type changes,
line days or unavoidable overtime, and necessary crane work. Any
core is paid over the full duration. Without cores, minimize temporary
pay plus overtime even allowing arbitrary worker-day distribution.
The resulting floors are nondecreasing in duration. No solver or hints.

## Decision

Exclude only completion days whose floor reaches the best verified
cost. Longer horizons still admit earlier schedules. Keep remaining
cost intervals open until the corresponding bounds match.
