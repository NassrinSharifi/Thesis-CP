## Question

Can 10 installations be scheduled within 1 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 9600 dispatch order and batch combinations, 22 passed minute replay.
The least expensive witness costs 314.000000000 workbook units. It finishes
Day 1 at 10:23, minute 623 from midnight,
143 minutes after opening. Earliest candidate minute
623. Positive stock by closing day, location and mm³
was []. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 250.000000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 194.000000000. Cost gap 38.2166% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
