## Question

Can 14 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Across 2912 batch and shift choices, 135 passed minute replay.
The least expensive witness costs 352.346000000 workbook units. It finishes
Day 2 at 10:20, minute 2060 from midnight,
1580 minutes after opening. Earliest candidate minute
2051. Positive stock by closing day, location and mm³
was [(1, 'F', 451000000), (1, 'S', 1895000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 272.346000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 249.537866666. Cost gap 29.1782% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
