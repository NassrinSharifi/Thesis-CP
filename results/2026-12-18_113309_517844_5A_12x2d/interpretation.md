## Question

Can 12 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 384 deterministic packing, crew, batching, crane timing and
advance welding combinations, 98 passed minute replay.
The least expensive witness costs 288.064971429 workbook units. It finishes
Day 2 at 10:01, minute 2041 from midnight,
1561 minutes after opening. Earliest candidate minute
1986. Positive stock by closing day, location and mm³
was [(1, 'F', 396971429), (1, 'S', 1668000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 222.064971429.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 220.965999999. Cost gap 23.2930% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
