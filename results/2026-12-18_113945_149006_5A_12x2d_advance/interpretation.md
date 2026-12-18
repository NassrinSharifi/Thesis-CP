## Question

Can 12 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 1248 batch and shift choices, 306 passed minute replay.
The least expensive witness costs 242.244971429 workbook units. It finishes
Day 2 at 10:11, minute 2051 from midnight,
1571 minutes after opening. Earliest candidate minute
2039. Positive stock by closing day, location and mm³
was [(1, 'F', 396971429), (1, 'S', 1848000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 222.244971429.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 220.965999999. Cost gap 8.7841% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
