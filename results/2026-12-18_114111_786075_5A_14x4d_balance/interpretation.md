## Question

Can 14 installations be scheduled within 4 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 3080 batch and shift choices, 1036 passed minute replay.
The least expensive witness costs 294.452599999 workbook units. It finishes
Day 4 at 09:49, minute 4909 from midnight,
4429 minutes after opening. Earliest candidate minute
4885. Positive stock by closing day, location and mm³
was [(1, 'F', 893000000), (2, 'F', 44133333), (3, 'F', 22133333), (3, 'S', 493333333)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 294.452599999.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 15.2536% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
