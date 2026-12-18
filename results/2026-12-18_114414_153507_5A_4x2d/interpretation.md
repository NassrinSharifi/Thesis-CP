## Question

Can 4 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 128 deterministic packing, crew, batching, crane timing and
advance welding combinations, 128 passed minute replay.
The least expensive witness costs 88.000000000 workbook units. It finishes
Day 1 at 09:56, minute 596 from midnight,
116 minutes after opening. Earliest candidate minute
560. Positive stock by closing day, location and mm³
was []. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 88.000000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 88.000000000. Cost gap 0.0000% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
