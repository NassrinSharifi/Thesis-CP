## Question

Can 10 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across load orders and last-weld deferral choices, 32 passed minute replay.
The least expensive witness costs 190.100600000 workbook units. It finishes
Day 2 at 09:55, minute 2035 from midnight,
1555 minutes after opening. Earliest candidate minute
2035. Positive stock by closing day, location and mm³
was [(1, 'F', 855600000), (1, 'S', 1245000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 190.100600000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 188.000000000. Cost gap 1.1050% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
