## Question

Can even perfect advance supply remove the last day with unchanged staffing?

## Interpretation

Rows list day, assemblers, full capacity and reserved person-minutes,
delivered unfinished units at opening and minutes to first assembly.
[[1, 0, 0, 0, 0, None], [2, 2, 1200, 406, 1, 0], [3, 0, 0, 0, 1, None], [4, 3, 1800, 900, 1, 28]]. Stock may include in-progress or precedence-blocked units.
Through day 3 capacity is 1200 versus 1302 required
person-minutes. This upper limit on useful work grants immediate supply,
unlimited cranes and no precedence delays.

Replayed project cost 111561883.643756 Toman, workload floor 93976000.000000,
gap 15.76% of verified cost. Finish Day 4 14:43
(minute 5203 from midnight, 4723 after opening). Global day interval
1 to 4, day gap 75.00%.
One deterministic calculation with no solver. [Run metadata](summary.json).

## Decision

Even perfect supply fails by 102 person-minutes. Day 4 is optimal only with this roster. Free staffing in the global test.
