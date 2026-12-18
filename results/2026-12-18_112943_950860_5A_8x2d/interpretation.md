## Question

Can 8 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 256 deterministic packing, crew, batching, crane timing and
advance welding combinations, 254 passed minute replay.
The least expensive witness costs 162.705253333 workbook units. It finishes
Day 2 at 09:49, minute 2029 from midnight,
1549 minutes after opening. Earliest candidate minute
614. Positive stock by closing day, location and mm³
was [(1, 'F', 211920000), (1, 'S', 493333333)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 162.705253333.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 146.000000000. Cost gap 10.2672% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
