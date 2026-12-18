## Question

Can 6 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 192 deterministic packing, crew, batching, crane timing and
advance welding combinations, 192 passed minute replay.
The least expensive witness costs 129.439000000 workbook units. It finishes
Day 2 at 09:37, minute 2017 from midnight,
1537 minutes after opening. Earliest candidate minute
584. Positive stock by closing day, location and mm³
was [(1, 'F', 24000000), (1, 'S', 415000000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 129.439000000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 113.000000000. Cost gap 12.7002% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
