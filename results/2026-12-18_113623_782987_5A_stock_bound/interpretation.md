## Question

Does the unavoidable overnight stock cost close the full cost gap?
Enumerate capacity-feasible manifests and overnight work states.
Relax within-day timing and keep only necessary delivery deadlines.

## Interpretation

One day costs at least 216.000000000. One welder cannot finish before
receiving closes. With one assembler, charge overtime beyond regular
capacity after the earliest arrival, or pay for the second assembler.
For three or more days the cheapest possible nonempty workforce per
pool is the smaller of one core over three days and one temporary day.
Even ignoring holding, the resulting floor is 196.000000000.

Two days require at least 188.000000000 including labour, one line-day,
one crane-day, distinct types, placement and volume-based direct fares.
Extra line or crane days, extra trips, warehouse use, temporary staff or
other excluded staffing choices add at least 2.000000000. Each warehouse crossing
needs both legs and each side still requires the volume minimum.
In the remaining branch one welder cannot supply everything on a single
day. Thus all cutting occurs on Day 1 and some delivery occurs on Day 2.
The last level requires placement for every unit. Its completion of all
placements requires all deliveries, so the only crane day must be Day 2.

Enumerated 30 ordered direct cargo patterns,
each possible overnight split and each count of started welds by type.
Grant all started welds immediate completion on Day 2. Count only
unavoidably blocked units as site stock. Factory stock includes started
modules and loose kits. For each Day 2 arrival, bound its time by missing
welds and truck return, then require room for assembly of all units
still blocked before arrival. If all plate types are cut in single batches, the first kit needs at least 39 minutes. A dispatch prefix too large for that window requires at least one extra change. Charge assembly overtime after regular hours for the largest unavoidable delivery delay. Minimum combined holding, repeat and overtime supplement is 1.803100000.
All relaxations favor cheaper schedules. This calculation uses the
verification tariffs and recurring identical days. See summary.json.

Full cost bounds 189.803100000 to 189.803100000, gap
0.000000%. No solver or hint. The witness in
[the control](../2026-12-18_113557_371151_5A_10x2d_carry/interpretation.md) passed independent replay.

## Decision

Retain the matching cost proof across all longer horizons.
