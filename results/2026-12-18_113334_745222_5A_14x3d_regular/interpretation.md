## Question

Can 14 installations be scheduled within 3 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 448 deterministic packing, crew, batching, crane timing and
advance welding combinations, 18 passed minute replay.
The least expensive final-day regular-time witness costs 326.631700000 workbook units. It finishes
Day 3 at 08:36, minute 3396 from midnight,
2916 minutes after opening. Earliest candidate minute
3396. Positive stock by closing day, location and mm³
was [(1, 'F', 21700000), (1, 'S', 1895000000), (2, 'S', 1715000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 289.631700000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 23.6027% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
