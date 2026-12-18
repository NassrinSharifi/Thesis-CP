## Question

Can 14 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 448 deterministic packing, crew, batching, crane timing and
advance welding combinations, 64 passed minute replay.
The least expensive witness costs 371.166000000 workbook units. It finishes
Day 2 at 10:13, minute 2053 from midnight,
1573 minutes after opening. Earliest candidate minute
2026. Positive stock by closing day, location and mm³
was [(1, 'F', 451000000), (1, 'S', 1715000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 261.166000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 32.7692% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
