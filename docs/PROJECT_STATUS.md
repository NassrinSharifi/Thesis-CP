# Project status

Updated: 2026-12-04.

Current phase: mathematical formulation drafted for user review.
Implementation remains gated on that review.

Completed:

- Standalone scaffold, accepted modeling plan, maintained agent setup,
  historical CP snapshot and provenance.
- `formulation/main.tex`: deterministic bi-objective specification with
  arbitrary instances/types/slices, explicit units and finite domains,
  twenty explained constraint groups, and CP-SAT representations.
- Session decisions recorded in `docs/CP_MODEL_PLAN.md`: one continuous
  constant-crew segment per active day; calendar-day core payroll;
  all-time storage capacity with overnight charges; consolidated truck
  trips with per-trip minimum and maximum volume.
- `formulation/main.pdf` compiled as 13 A4 pages with the existing MiKTeX
  installation; all pages rendered and visually inspected, with no clipping,
  overfull boxes, undefined references or duplicate PDF anchors. No packages or
  environments were installed.

The draft specifies exact interval calendars, crew-duration multiplication,
simultaneous shared labour, eligible crane occupancy/release, cutting
sequence and setup carryover, optional warehouse/direct routing, indivisible
consolidated transport with vehicle return occupancy, and all-time storage.
It does not claim that any of these features are implemented or solver-tested.

Review items:

- Full-kit plate consumption, shared factory storage, and work-in-progress
  footprint/support-space assumptions.
- Whether a module may change crane between active days.
- Whether setup and single-piece cutting must fit one uninterrupted day.
- Depot round trips, route-pure consolidation, actual vehicle calendars,
  shared/separate fleet eligibility, and any final underfilled-trip exception.
- Strong all-lower-level precedence versus local support predecessors.
- Actual engineering effort/classes, crew/capacity bounds, calendars,
  handover, horizon, setup/travel times, costs and exact scaling.

Validation boundary:

- Mathematical dimensions, finite domains and stated CP-SAT constructions
  reviewed; official API documentation consulted. Installed solver behavior
  has not been exercised because implementation is not authorized yet.
- Compilation succeeds with package auto-installation and shell escape
  disabled. The installed longtable emits a known ignored infinite-glue
  warning when splitting tables; rendered pages are inspected for layout.
  See the upstream [LaTeX issue](https://github.com/latex3/latex2e/issues/1907).
- No optimization model/solver code, optimization results, new Git repository,
  or vault edits were created. Historical archive files remain unchanged.

After formulation review: reviewed data schema, implementation, installed
API checks, independent physical-feasibility checks, discriminating small
scenarios, and only then full-scale experiments.
