# 432-module case-study solution

The selected schedule installs all 432 modules in **12 days**, finishing at
**15:59 on day 12**. Independent replay verified the cutting, welding,
shipments, resources, storage and installation order. Its cost under the
synthetic operating tariffs is **1,805,020,579.503324 Toman**. This improves
the least-cost verified day-12 seed by **11,475,000 Toman**. Retiming
assembly saved 6,375,000 Toman. Pricing staffing against the actual crew
peaks saved another 5,100,000 Toman by removing two excess temporary welders
on day 11.

[Selected operational schedule](../results/2026-12-11_130809_093980_case_study_verified_schedule/schedule.json)
· [Independent replay and window results](../results/2026-12-11_130809_093980_case_study_verified_schedule/summary.json)
· [Mathematical formulation](../formulation/main.pdf)

The faster verified alternative finishes at **15:34 on day 12** and costs
**2,010,160,000 Toman**. Both finish on the same project day. With duration
measured in days, the selected schedule has the better observed cost and
provides the result for the day-12 cost objective. The fastest alternative
remains available as a schedule benchmark.

## Plan by day

Fabrication cuts 144 plates and completes 36 welds per day. The plan hires
12 core welders and 12 core assembly workers. Temporary crews vary by day.
Trip counts include both legs of warehouse deliveries and each trip's
empty return in the minute schedule.

| Day | Modules installed | Direct trips | Factory to warehouse | Warehouse to site | Temporary welders | Temporary assemblers |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 30 | 5 | 2 | 2 | 4 | 0 |
| 2 | 39 | 3 | 9 | 9 | 3 | 2 |
| 3 | 38 | 4 | 8 | 8 | 1 | 4 |
| 4 | 25 | 2 | 7 | 7 | 1 | 1 |
| 5 | 44 | 4 | 2 | 2 | 3 | 4 |
| 6 | 34 | 4 | 2 | 2 | 1 | 3 |
| 7 | 37 | 3 | 4 | 4 | 6 | 6 |
| 8 | 40 | 3 | 9 | 9 | 3 | 3 |
| 9 | 37 | 5 | 7 | 7 | 6 | 3 |
| 10 | 32 | 4 | 8 | 8 | 0 | 1 |
| 11 | 35 | 3 | 3 | 3 | 1 | 2 |
| 12 | 41 | 4 | 2 | 2 | 1 | 6 |

## What is certified

- **Completion day:** the global lower bound is six days and the verified
  upper bound is 12 days. The global 11-day relaxation returned `UNKNOWN`
  in 45.31 seconds. The 216-module tail search returned `UNKNOWN` in 65.16
  seconds. That search held the first six days fixed and let cut and truck
  times, welds and assembly move while preserving the line order, kit matches,
  routes and manifests. Its scope is an incumbent neighborhood.
  [Global deadline check](../results/2026-12-11_125410_947837_case_11_day_bound/summary.json)
  · [Coupled tail check](../results/2026-12-11_125657_099656_case_study_tail_deadline/summary.json)
- **Cost by day 12:** the global lower bound is **874,392,000 Toman**.
  Relative to the selected verified schedule, the remaining gap is **51.56%**.
  The cost proof and any improvement in project days remain open.
  [Deadline cost bound](../results/2026-12-11_123200_140220_day_planning_hinted_master/summary.json)

The 36-module tail control rebuilt the original final day in 0.36 solver
seconds and independently replayed the full 432-module timetable. In this
control, CP-SAT's `OPTIMAL` status certifies feasibility of the fixed
deadline test, which has no objective. [Tail control](../results/2026-12-11_130146_324577_case_study_tail_deadline/summary.json)

The 12-day case-study deliverable is the least-cost verified schedule
found under that deadline. The bounded tests give no basis for repeating
the same settings. The next step toward a proof or a shorter schedule is to
relax the fixed cut order and manifest choices within the deadline search
or to derive a stronger globally valid bound. The geometry is from the
case study and the operating inputs are synthetic.
