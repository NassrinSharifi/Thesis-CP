## Question

Can 12 installations be scheduled within 3 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 384 deterministic packing, crew, batching, crane timing and
advance welding combinations, 36 passed minute replay.
The least expensive final-day regular-time witness costs 283.704728573 workbook units. It finishes
Day 3 at 08:12, minute 3372 from midnight,
2892 minutes after opening. Earliest candidate minute
3372. Positive stock by closing day, location and mm³
was [(1, 'F', 386728573), (1, 'S', 1668000000), (2, 'S', 650000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 248.704728573.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 220.965999999. Cost gap 22.1141% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
