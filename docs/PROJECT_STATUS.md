# Project status

Updated: 2026-12-09.

Current phase is implementation and verification. The December 9
formulation describes the compact CP-SAT encoding of the reviewed model.

- `formulation/main.tex` and `formulation/main.pdf` hold the deterministic
  two-objective model with individual equation labels, index ranges,
  and explanations. The formulation describes storage intervals and
  their midnight charges.
- The previous PDF and its markup are preserved as `formulation/main-annotated.pdf`.
  The [formulation review log](FORMULATION_REVIEW_LOG.md) records the applied
  changes. Identical repeated slices now share one ordered level set, with
  assembly timing tracked per slice.
- Interchangeable plate copies and modules are matched to cuts, kits and
  trip manifests. Dedicated route pools bound consolidated trips through
  empty return. The first site delivery defines site start. One placement
  interval reserves the chosen crane at the start of assembly. Factory
  loading and site unloading fit regular shifts, and trip volume has an
  upper bound with a nonempty load requirement.
- MiKTeX compiled the specification with package installation and shell
  escape disabled. The PDF pages were rendered and inspected. The installed
  longtable can emit an ignored infinite-glue warning when splitting tables.

- The Python pipeline loads the structural workbook and two parameter
  workbooks, builds each objective separately, and independently checks
  extracted schedules. Each output folder contains solver and application
  logs, input and notebook snapshots, results tables, and plots.
- The case-study parameter workbooks contain synthetic Toman inputs to test
  the real 432-module structure. The test uses sequential slices, crane
  placement on levels 3–11, and optional warehouse routing. It uses fixed
  project days per level, cut sequences and load membership. Capacity
  checks use minute-level occupancy by plate and module.
- On the small workbook, cost minimization proved a cost of 88 synthetic
  currency units (completion at minute 599). The best completion-time run
  verified a 553-minute schedule with a lower bound of 547 minutes. The
  solver reached the time limit before proving the makespan optimum.
- Both real-structure test runs returned independently verified schedules
  for all 432 modules. The cost run found 2,217,890,000 Toman at minute
  34,080. The makespan run found 33,932 minutes at 3,136,790,000 Toman,
  with a 33,911-minute lower bound. Both reached their search limits.
  The cost schedule used the warehouse for 60 bundles and the direct
  route for four. The makespan schedule sent all 64 bundles directly.
  Bounds apply to the restricted case-study test.
- The first full case-study runs used 1,800-second limits, four CP-SAT
  workers and a 0.01% relative gap target. Neither unhinted solve found
  an incumbent. The final lower bounds were 246,592,000 Toman for cost
  and 2,189 minutes for makespan. The logs are in the December 9
  01:04 and 01:38 run folders.
- The compact full model built and validated on the laptop with 366,885
  variables and 544,929 constraints and about 410 MiB peak process memory.
  The small full-model runs proved both objectives independently: cost 88
  synthetic units and makespan 553 minutes. Both schedules passed replay.
- Both earlier restricted schedules were reproduced by fixing their
  operational decisions in the full CP-SAT model. Independent replay of
  the resulting schedules confirmed both objective values. The full
  notebook now uses these verified starting schedules and reports
  warm-start completion, search start and first incumbent separately.
- The model adds calendar-aware assembly and unavoidable-cost lower
  bounds plus daily labour workload constraints. Before work-window pruning,
  the full instance built with 366,885 variables and 544,979 constraints.
- A four-worker full makespan pilot returned a verified 33,932-minute
  schedule and a 6,490-minute lower bound. Its first incumbent arrived at
  116.73 solver seconds. The 180-second setting yielded 301.27 seconds
  of solver wall time and sampled peak process RSS of 2,967 MiB.
  The eight-worker repeat accepted the same hint but the process exited
  during search without a final response. Available system memory was
  about 389 MiB around the exit. The cause of the process exit was not
  established. The laptop configuration remains at four workers.
- The four-worker cost pilot with CP-model probing disabled accepted the
  starting schedule after 57.70 solver seconds. At 146.35 seconds,
  CP-SAT's graph-constraint neighborhood improved cost from 2,217,890,000
  to 2,215,340,000 Toman at the same 34,080-minute makespan. The returned
  schedule passed independent verification. The lower bound was
  506,608,000 Toman and the exact gap remained open. Solver wall time
  was 204.48 seconds for the 180-second setting and sampled peak
  process RSS was 4,111 MiB. The eight-worker cost run was skipped
  following the eight-worker makespan process exit.
- A separate fixed replay reproduced the improved cost incumbent in the
  full encoding. The cost notebook uses that run when available and falls
  back to the original verified cost schedule. The cost pilot is one
  experiment with probing disabled and does not isolate probing's effect
  from the other differences against the unhinted baseline.
- The full encoding now applies work windows before creating daily welding
  and assembly segments. The case study uses 18,468 work segments,
  down from 20,736. It builds with 346,473 variables and 478,559 constraints,
  and its analytical completion lower bound rises from 6,490 to 6,580
  minutes. Both restricted warm starts replayed at their original costs
  and completion times through the tightened full encoding.
- In the matched four-worker cost pilot at 21:52 on December 9,
  the first incumbent arrived at 65.99 solver seconds. The run returned
  the original 2,217,890,000 Toman seed and a 506,608,000 Toman lower bound
  after 189.19 solver seconds. The earlier pilot with the same seed and
  settings reached 2,215,340,000 Toman after 204.48 solver seconds. The
  work windows produce a smaller encoding and a stronger analytical
  makespan bound. Cost-search performance remains uncertain. The
  improved 2,215,340,000 Toman schedule also replayed through the
  tightened encoding and remains the notebook's preferred cost hint.
- The subsequent 1,800-second full makespan solve accepted the hint at
  103.18 seconds and returned the same 33,932-minute makespan and
  6,580-minute bound. Actual solver wall time was 2,083.15 seconds.
- The diagnostic notebook for assembly-only makespan retains assembly
  staff, cranes, shifts and installation precedence. The first relaxation
  pilot built with 12,267 variables and improved its packed 10,685-minute
  assembly seed to a verified 9,645 minutes. Its lower bound stayed at
  6,580 minutes. This assembly schedule assumes optimistic releases.
- With the crane-launch workload bound, the assembly diagnostic has
  11,835 variables and 18,207 constraints. The four-worker 180-second
  pilot returned a verified 9,625-minute assembly witness and a
  6,664-minute lower bound. This raises the transferable full makespan
  floor by 84 minutes. The full encoding now derives and uses this
  analytical bound directly. It builds with 345,555 variables,
  477,437 constraints and 18,366 work segments. The verified full
  incumbents of 33,932 minutes and 2,215,340,000 Toman replayed
  through that encoding.
- A four-worker, 90-second neighborhood pilot reopened the timing of the
  last two slice-levels, 216 cuts and four exclusive trips around the verified
  makespan schedule. It improved completion from 33,932 to 32,332
  minutes and synthetic cost from 3,037,340,000 to approximately
  2,941,571,564 Toman. The complete schedule passed independent
  verification. Its 32,258-minute lower bound is local to the
  neighborhood. The new notebook defaults to this result as the seed
  for a four-level trial when its verification record is present.
