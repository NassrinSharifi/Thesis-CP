## Question

Can 12 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 2496 batch and shift choices, 1456 passed minute replay.
The least expensive witness costs 229.699942857 workbook units. It finishes
Day 2 at 09:59, minute 2039 from midnight,
1559 minutes after opening. Earliest candidate minute
2029. Positive stock by closing day, location and mm³
was [(1, 'F', 851942857), (1, 'S', 1848000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 222.699942857.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 220.965999999. Cost gap 3.8023% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
