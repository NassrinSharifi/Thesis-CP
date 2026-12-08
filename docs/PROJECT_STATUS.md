# Project status

Updated: 2026-12-08.

Current phase is implementation and verification using the reviewed
December 8 formulation.

- `formulation/main.tex` and `formulation/main.pdf` hold the deterministic
  two-objective model with individual equation labels, index ranges,
  and one-line explanations. Inventory events are stated as numbered formulas.
- The previous PDF and its markup are preserved as `formulation/main-annotated.pdf`.
  The [formulation review log](FORMULATION_REVIEW_LOG.md) records the applied
  changes. Identical repeated slices now share one ordered level set, with
  assembly timing tracked per slice.
- Stock and cargo use type quantities. Cutting uses ordered positions and
  common setup times. Dedicated route pools bound consolidated trips through
  empty return. The first site delivery defines site start, with timing
  chosen by the trip schedule. The updated draft also separates crane
  placement from the remainder of assembly, uses level and volume lookups,
  and applies regular-shift handling at the factory and site without a
  minimum truckload.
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
- The full case-study notebook is prepared with separate 1,800-second
  objective runs and a 0.01% relative gap target. The unrestricted model
  build and solves are pending manual launch. Live telemetry reports both
  incumbent and bound changes. Revised plots were regenerated from the
  saved restricted runs, without starting a solve.
