# Two-module CP-SAT pilot

Start with the [walkthrough notebook](../notebooks/08_two_module_day_planning.ipynb).
The [isolated pilot code](../src/day_planning/pilot.py) builds the daily planner
and minute scheduler. It calls the existing full-minute model only for the
comparison and uses the existing independent verifier to replay the schedules.
The [recorded run](../results/2026-12-11_115727_919190_two_module_day_planning/summary.json)
contains the settings, model sizes, solver statuses, daily candidates and
window states. Each scenario folder contains its normalized input and one
paired schedule file per feasible finish day. Schedule times are minutes
from midnight at the start of project day 1. Raw schedule bucket indices
start at zero.

## Experiment

Each model uses the same fixed fabrication sequence, two day-one direct
deliveries, one module per truck, one assembly worker and one crane.
A needs four copies of a plate type and B needs five. Ten minutes per copy
give the agreed 40- and 50-minute kits. The fixed welds end at 13:40 and
14:20, respectively. A precedes B in installation. Each installation
requires 45 person-minutes and starts with a five-minute crane placement.
Receipt is allowed through 16:00. All operating inputs and tariffs are
synthetic. The added truck is a fleet-availability scenario, with a common
price per trip and no extra truck acquisition tariff.
The shared [input fixture](../data/parameters/two_module_pilot.json) holds the
operating parameters and the three scenario definitions.

1. **Daily planner.** At each tested finish day, CP-SAT enumerates the
   assembly start/finish day combinations that satisfy the day workload
   budgets and level order. It records the best relaxed cost for each
   combination. Both kits, welds and trip quantities are fixed commitments.
   The relaxed cost prices pay days, placements, trips and occupancy at
   midnight, plus any overtime required by the aggregate work budget. It
   can miss overtime forced by late unloading.
2. **Minute scheduler.** For each combination, CP-SAT chooses day-one
   load starts, constrained by the end of welding and by simultaneous
   truck use through empty return. It schedules that day's assembly under
   exact releases, crew overlap, crane placement and predecessor order.
   The end-of-day state transfers remaining work, site stock and placement
   status to day two. In this fixture every trip returns before midnight
   and the store can hold both modules simultaneously. Daily work totals
   are flexible during reconstruction. The window chooses their actual
   allocation and reports it in the schedule.
3. **Reference.** The existing full-minute CP-SAT model solves the
   matching case over both days. At each exact finish day it minimizes
   cost and then minimizes completion minute among equal-cost schedules.
   The same verifier independently checks the extracted schedules and
   recomputes the physical resource use and costs.

The pilot enumerates all day combinations only because the instance has
two modules and two days. The minute scheduler constructs one timetable
per combination, choosing less overtime, then more completed work and
earlier local events. The full-minute reference supplies the optimality
proofs reported here. The pilot does not infer global infeasibility from a
failed continuation of one fixed state. It adds no Benders cuts.

## Results

| Scenario | Exact finish day | Daily cost bound | Best window schedule | Full-minute reference |
|---|---:|---:|---|---|
| One truck, regular hours | 1 | 63 | Infeasible | Infeasible |
| One truck, regular hours | 2 | 90 | 08:35, cost 90 | 08:35, optimum 90 |
| One truck, overtime allowed | 1 | 63 | 16:35, cost 98 | 16:35, optimum 98 |
| One truck, overtime allowed | 2 | 90 | 08:35, cost 90 | 08:35, optimum 90 |
| Two trucks, regular hours | 1 | 63 | 16:00, cost 63 | 16:00, optimum 63 |
| Two trucks, regular hours | 2 | 90 | 08:01, cost 90 | 08:01, optimum 90 |

Costs are synthetic units. Day 1 with one truck and regular hours has a
feasible daily profile. The minute scheduler proves that profile has no
timetable given the fixed fabrication. Once day 2 is allowed, it finds the
expected split for B. Day 1 covers ten minutes including placement, and day
2 covers the remaining 35 minutes.

In the overtime scenario, finishing on day 1 costs 98 versus 90 on day 2.
The 35-minute overtime premium exceeds the extra 22 in core wages and 5 in
holding. The two-truck day-2 result deliberately holds the final installation
until day 2 to measure the exact-day cost curve. Its least-cost plan with a
deadline of day 2 is the day-1 plan at 63. The comparison uses exact-day
rows so the earliest-day result and the cheapest-by-deadline result can
both be read from the same six cases.

Before presolve, the daily planner has 13 variables for day 1 and 21 for
day 2. The largest window has 12, and the full-minute reference ranges from
279 to 308. These figures describe this fixed-input pilot. To measure
scalability, later tests need to release fabrication and logistics choices,
vary structure size, and measure memory, solve time and reconstruction retries.

## Methods and reading

- **Aggregate planning and short detailed windows.** Li and Ierapetritou
  (2010) describe using capacity information in an aggregate production
  plan and scheduling a shorter horizon in detail. Our pilot uses the same
  general idea of two time scales, with CP-SAT for both tasks and a physical
  midnight state between the two days. Search
  `"rolling horizon" "planning and scheduling integration" "production capacity"`.
  [Li and Ierapetritou, Chemical Engineering Science](https://doi.org/10.1016/j.ces.2010.08.010)
- **Interval scheduling and shared capacity.** A full trip is one interval
  against the truck pool. Assembly intervals share the worker, and placement
  intervals share the crane. Search
  `"CP-SAT" "interval variables" "cumulative" scheduling`.
  [OR-Tools scheduling example](https://developers.google.com/optimization/scheduling/job_shop)
  · [Bleukx et al., CP 2025](https://drops.dagstuhl.de/entities/document/10.4230/LIPIcs.CP.2025.6)
- **A later feedback experiment.** Hooker (2007) links planning and
  scheduling with proved cuts. Search
  `"logic-based Benders decomposition" "planning and scheduling" feasibility cuts`.
  [Hooker, Operations Research](https://doi.org/10.1287/opre.1060.0371)

Bibliographic details were checked against publisher or bibliographic
records. Zotero verification is pending.
