## Question

Can 14 installations be scheduled within 3 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 1568 batch and shift choices, 68 passed minute replay.
The least expensive witness costs 324.922700000 workbook units. It finishes
Day 2 at 10:25, minute 2065 from midnight,
1585 minutes after opening. Earliest candidate minute
2026. Positive stock by closing day, location and mm³
was [(1, 'F', 27700000), (1, 'S', 1895000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 277.922700000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 23.2009% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
