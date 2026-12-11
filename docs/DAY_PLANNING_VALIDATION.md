# Day-planning validation

Open the [validation notebook](../notebooks/09_day_planning_validation.ipynb)
to read the [recorded run](../results/2026-12-11_121935_439084_day_planning_validation/summary.json)
and reproduce it. The [benchmark driver](../src/day_planning/validation.py)
keeps the existing full-minute reference and daily master. The new
[one-day assembly scheduler](../src/day_planning/assembly_windows.py) builds
only the assembly and placement intervals present in each window.

## What we compared

The standard 28-module case uses the historical day-one workbook snapshot.
The stress case caps assembly at four core workers and zero temporary
workers, with the original 600-minute maximum assembly shift. Its 2,604
required person-minutes exceed the 2,400 that can be supplied on day 1.
The workload inequality proves a two-day lower bound under those settings.

The cold daily master can vary production, staffing, routing and cargo.
It minimizes completion day and then, in a separate run, minimizes cost
under the scenario deadline. Strict reconstruction fixes the cost plan's
daily totals and searches for its timed realization. Its solver statuses
apply to that plan. The full-minute reference minimizes cost under the
same day deadline and receives a verified schedule as a warm start.

The assembly windows start from a verified minute schedule. They fix
cutting, welds and logistics, and preserve the assembly days, crews,
segment lengths and crane assignments. Each window retimes work and
placements, respecting truck arrival times, workforce, level order and
peak site volume. At midnight it records the site stock and remaining
assembly, along with upstream inventories, the last cutting-line
settings and any trucks still occupied by the fixed upstream schedule.
The verifier then replays the whole timetable.

## 28-module results

| Case | Certified earliest day | Global cost lower bound | Best verified cost | Full-minute reference | Assembly windows |
|---|---:|---:|---:|---|---|
| Standard | 1 | 115,454,000 Toman | 158,444,000 Toman | Day 1, 18:00 | Day 1, 17:38 |
| Four assembly workers | 2 | 117,099,347 Toman | 165,895,778 Toman | Day 2, 17:44 | Day 2, 17:44 |

The standard cost gap is 27.13% and the stress-case gap is 29.41%.
Both full-minute cost calls found verified schedules at those costs within
25 solver seconds. The matching global bounds for the day objective and
the verified completion days certify the earliest days. The two dates'
cost optima remain open.

The cold daily cost plan for the standard case returned `UNKNOWN` during
strict reconstruction after 12 solver seconds. The strict check for the
stress plan proved that particular plan infeasible. A fixed-logistics
repair produced the stress-case witness. The one-day windows replayed both
cases independently and carried 19 modules with a total of 1,845 remaining
person-minutes into day 2 of the stress case. These modules had not yet
started assembly. The two-module regression separately checks an unfinished
installation whose crane placement is already complete.

The historical 28-module schedule at 17:10 is still the earlier verified
finish on day 1 and costs 243,049,000 Toman. The 17:38 and 18:00 results
shown above compare the **same lower-cost commitment**. Completion day and
cost are the thesis objectives, with minutes available for replay and
diagnosis.

## 432-module smoke test

The cold master reached neither a day candidate nor a cost candidate in
the 20-second settings. The independent assembly-window check started
from the established 12-day witness and solved 12 local windows.
The largest window had 180 original variables and the windows took
approximately 58 seconds in total. The complete replay finished on day 12
at 16:00 for 2,005,410,000 Toman, saving 4,780,000 Toman in assembly/crane
overtime and finishing two minutes earlier than its 12-day seed.

In a [second short run](../results/2026-12-11_123200_140220_day_planning_hinted_master/summary.json),
the planner used the verified schedule as a hint and the existing reduced
presolve settings together. It found a relaxed day-12 cost of approximately
1,272,416,100 Toman in the 20-second setting. Strict reconstruction returned
`UNKNOWN` after roughly 12 seconds. The analytical day bound is six days
and the cost bound for the day-12 deadline is 874,392,000 Toman, a 56.40%
gap to the verified schedule. The retry changes both hinting and presolve,
so it cannot isolate which change helped.

The 180-variable figure describes assembly retiming around a fixed
upstream schedule. The full project-wide search includes additional
decisions and constraints. For the next check, focus on yielding a
reconstructable daily plan without inheriting cut and shipment choices from
the witness. Preserve the existing reference code and input snapshots for
that comparison.
