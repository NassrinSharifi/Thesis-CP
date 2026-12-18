## Question

Does the unavoidable overnight stock cost close the full cost gap?
Enumerate capacity-feasible manifests and overnight work states.
Relax within-day timing and keep only necessary delivery deadlines.

## Interpretation

The earlier one-day certificate gives 132.000000000 after checking
that every normalized input except the horizon agrees. For three or more days the cheapest possible nonempty workforce per
pool is the smaller of one core over three days and one temporary day.
Even ignoring holding, the resulting floor is 137.000000000.

Two days require at least 129.000000000 including labour, one line-day,
one crane-day, distinct types, placement and volume-based direct fares.
Extra line or crane days, extra trips, warehouse use, temporary staff or
labour overtime or any repeat batch add at least 1.000000000. Each warehouse crossing
needs both legs and each side still requires the volume minimum.
In the remaining branch whole batches delay the earliest kit to at least 43 minutes after opening. One welder cannot supply everything on a single
day. Thus all cutting occurs on Day 1 and some delivery occurs on Day 2.
The last level requires placement for every unit. Its completion of all
placements requires all deliveries, so the only crane day must be Day 2.

Enumerated 3 ordered direct cargo patterns,
each possible overnight split and each count of started welds by type.
Grant all started welds immediate completion on Day 2. Count only
unavoidably blocked units as site stock. Factory stock includes started
modules and loose kits. For each Day 2 arrival, bound its time by missing
welds and truck return, then require room for assembly of all units
still blocked before arrival. Minimum holding is 0.210000000.
All relaxations favor cheaper schedules. This calculation uses the
verification tariffs and recurring identical days. See summary.json.

Full cost bounds 129.210000000 to 129.210000000, gap
0.000000%. No solver or hint. The witness in
[the control](../2026-12-18_114406_935204_5A_6x2d_carry/interpretation.md) passed independent replay.

## Decision

Retain the matching cost proof across all longer horizons.
