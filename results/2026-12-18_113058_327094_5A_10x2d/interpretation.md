## Question

Can 10 installations be scheduled within 2 days and projected
through every midnight? What cost interval survives full replay?

## Interpretation

Of 320 deterministic packing, crew, batching, crane timing and
advance welding combinations, 264 passed minute replay.
The least expensive witness costs 201.157500000 workbook units. It finishes
Day 2 at 10:01, minute 2041 from midnight,
1561 minutes after opening. Earliest candidate minute
1957. Positive stock by closing day, location and mm³
was [(1, 'F', 210000000), (1, 'S', 947500000)]. All staff, shipments, stock and costs were checked by replay.

The fixed daily projection returned OPTIMAL at 189.157500000.
The free daily relaxation returned OPTIMAL. Conditional on the
projection assumptions its lower bound combined with the workload floor
is 188.000000000. Cost gap 6.5409% of the verified upper
bound for this horizon. Neither search used hints. One worker and seed 0,
30 seconds per daily solve. See [metadata](summary.json).

## Decision

Retain the replayed schedule. Compare horizons separately. Only matching
bounds certify cost. A daily solution alone cannot certify minute feasibility.
