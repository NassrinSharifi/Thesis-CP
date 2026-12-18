## Question

Can indivisible module sizes improve the transport floor across all dispatches?

## Interpretation

Each truck holds at most k modules larger than capacity/(k+1).
Factory occupancy before loading and site occupancy upon delivery also
limit each manifest. For each leg take the larger of the volume and
indivisible count floors. Old and new counts {'F': (2, 2), 'S': (1, 1)}. A direct trip
serves both legs. Minimize the piecewise linear fare at zero and the two
count breakpoints. Fares 3250000.000000 and 3250000.000000 Toman.
The one-batch cutting floor is attained in 2C, so no positive universal
repeat-change penalty is possible here.

Replayed project cost 111561883.643756 Toman, workload floor 93976000.000000,
gap 15.76% of verified cost. Finish Day 4 14:43
(minute 5203 from midnight, 4723 after opening). Global day interval
1 to 4, day gap 75.00%.
One deterministic calculation with no solver. [Run metadata](summary.json).

## Decision

Keep the existing floor. No improvement.
