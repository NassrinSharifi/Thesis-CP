## Question

Can 14 installations be scheduled within 3 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 2016 batch and shift choices, 588 passed minute replay.
The least expensive witness costs 279.160133333 workbook units. It finishes
Day 3 at 09:49, minute 3469 from midnight,
2989 minutes after opening. Earliest candidate minute
3445. Positive stock by closing day, location and mm³
was [(1, 'F', 893000000), (2, 'F', 22133333), (2, 'S', 1245000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 279.160133333.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 10.6112% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
