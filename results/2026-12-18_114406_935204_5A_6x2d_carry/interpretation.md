## Question

Can 6 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across load orders and last-weld deferral choices, 48 passed minute replay.
The least expensive witness costs 129.210000000 workbook units. It finishes
Day 2 at 09:49, minute 2029 from midnight,
1549 minutes after opening. Earliest candidate minute
1968. Positive stock by closing day, location and mm³
was [(1, 'F', 210000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 129.210000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 113.000000000. Cost gap 12.5455% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
