# Agreed CP-SAT modeling plan

## Research direction adopted December 10, 2026

Develop an OR-Tools CP-SAT scheduling model that quantifies what a project
manager can save or deliver sooner through credible operational decisions.
The reference structure has 432 modules, four plates per module and two
slices. The reported unoptimized duration of about three months is context.
Read dimensions and plate requirements from data. Demonstrate scalability
on a larger synthetic structure with more slices and five or more plates
on at least some modules. State which engineering parameters are synthetic.

1. Review the physical decisions and formulate the simplest faithful model.
   Use the previous MILP and CP work as historical comparisons. Document
   which assumptions changed before comparing runtimes or objective values.
2. Implement the reviewed formulation and independently replay schedules
   on 2–14-module instances. Check both objectives against hand calculations
   or enumeration on the smallest tractable instances.
3. Solve the case study for each objective. Minimize cost under successive
   completion deadlines to investigate the trade-off. Record which actual
   resource, routing or staffing decisions change. Distinguish feasible
   alternatives from certified nondominated points. Report a flat frontier
   if supported by the data.
4. Repeat on larger synthetic data with recorded hardware, workers, seeds
   and time budgets. Report model size, peak memory, time to first feasible
   schedule, best schedule, valid global bound and remaining gap. Agree on
   decision-relevant tolerances before interpreting runs. Proceed to
   sensitivity analysis once schedule validity, case-study decision quality
   and larger-instance performance are demonstrated.

For a stalled solve, identify whether building, finding a schedule, improving
it, or proving its quality is limiting. Compare competing explanations under
matched budgets. Investigate object identity, symmetry, time granularity,
calendar expansion and bound strength independently. For aggregation, show
how to reconstruct physical schedules. For coarser time, measure rounding
effects on feasibility and both objectives. Consult primary methods sources
and test applicable CP-SAT scheduling constraints, hints, symmetry breaking,
redundant bounds, worker portfolios and neighborhood search selectively.
Record the hypothesis, comparison, result and decision before retaining code.

Assembly person-minutes are estimated workload. Reserve the entire final crew
through the first whole minute that covers the estimate across all workdays.

### December 11 day-based case-study formulation

The [case-study formulation](../formulation/main.pdf) contains the day-based
model, including the daily planner's retained constraints, the
minute scheduling interface, and the two-module handoff. Use Git history
to retrieve earlier formulations.

The [two-module pilot](TWO_MODULE_PILOT.md) checks the interface with fixed
fabrication and day-one deliveries under one-truck, overtime and two-truck
scenarios. The full-minute reference certifies the results for the matched
inputs. Larger instances and broader decision choices remain to be tested.

The [28-module validation and 432-module smoke](DAY_PLANNING_VALIDATION.md)
test daily choices with strict reconstruction and test one-day assembly
windows around independently replayed upstream commitments. The next
implementation question is constructing an executable plan from new daily
choices while preserving the general boundary state.

The [28-module checkpoint pilot](DAY_PLANNING_VALIDATION.md#within-day-checkpoint-comparison)
tested two within-day checkpoints under matched strict reconstruction
and repair budgets. Neither planner produced a new replay-verified
schedule. Keep checkpoints optional and diagnose the fixed decisions
that prevent minute reconstruction on the 28-module case before testing
larger instances.

The [single-group diagnostic](DAY_PLANNING_VALIDATION.md#which-daily-commitments-block-reconstruction)
identified insufficient welding capacity before the last factory loading
start in both saved cost plans. Test a necessary final-day weld-to-load
workload constraint on the 28-module inputs before spending another
case-study run on general checkpoints.

The [case-study solution](CASE_STUDY_SOLUTION.md) records the verified
12-day schedule selected for its cost. Freeze this mathematical
specification for the baseline. The bounded 11-day checks leave the
global optimum unresolved.

**[STANDARD] Objectives and scope.** Minimize project duration in days and
total cost as separate objectives. Fabrication starts the project clock and
the last module installation ends it. Use deterministic operating inputs
within each scenario and integer quantities, resource counts, and minute
timing. Compare the best verified costs and valid bounds under successive
completion-day deadlines. Use minutes for operation durations, resource
occupancy, overtime, and verification. The case-study geometry and quantities
are real. Operating inputs are synthetic and the engineer's three-month
estimate gives context.

**[ASSUMPTION] Day convention confirmed December 11.** Every calendar day
is a working day, including weekends. Count the date of first fabrication
work as day one and report the day of the final installation. If fabrication
starts on Friday and the last module is installed on Monday, report four
project days. Stage shifts and authorized overtime govern operation timing
within each day.

**[STANDARD] Day decisions and minute scheduling.** The day plan chooses
outputs by type, truckloads and route, workforce and overtime, crane use,
and installation progress by slice and level. Test short, linked scheduling
windows for those choices. A weld consumes a complete plate kit. A trip
can load only completed modules and occupies its truck through empty return.
Assembly can use a module once unloading and its installation predecessors
are complete. Actual shifts, shared resources and stock capacity determine
whether any of these handoffs can occur on the same day. Carry line setup,
type inventories, unfinished work, slice-level progress and any occupied
trucks across windows. Check storage at every inventory event and charge
holding at midnight. Preserve the existing rules for permitted overnight
pauses and verify the reconstructed project schedule end to end.

**[ASSUMPTION] Initial scheduling windows.** Try one day at a time. Reopen
earlier decisions in a longer window when a boundary choice prevents
continued scheduling. The window length is an experimental choice. Failure
for a fixed boundary state or a fixed set of day decisions establishes
failure under those restrictions when proved. A verified schedule supplies
an upper bound. A global lower
bound requires a valid relaxation or proved exclusions that hold across the
full feasible set. The December 9 minute implementation remains the
comparison baseline. On small instances, compare both objectives with the
minute reference under matched assumptions and the same day convention
before testing scale.

#### Two-module hand calculation

Assume a synthetic direct-delivery example with one cutting line, one welder,
one crane and a one-person assembly crew. A and B need 45 minutes each with
that crew, including five minutes of crane placement at the start, and A
must be installed before B. The site assembly window closes at 16:00.
Each truck can hold one module in this example. Loading, driving, unloading
and returning take 10, 30, 10 and 30 minutes, respectively. The truck
calendar allows the returns shown below.

| Module | Cut full kit | Weld | Unloaded with one truck | Assembly with one truck |
|---|---|---|---|---|
| A | 12:00–12:40 | 12:40–13:40 | 14:30 | 14:30–15:15 |
| B | 12:40–13:30 | 13:40–14:20 | 15:50 | 15:50–16:00, then 35 minutes on day two |

A's truck loads at 13:40 and returns at 15:00. That return delays B's load
until 15:00 even though B is welded by 14:20. The 90 minutes of total
assembly easily fit the daily shift as a workload. Only ten minutes remain
when B reaches the site. If a second truck is available, B can load at 14:20,
finish unloading at 15:10 and assemble from 15:15 to 16:00 on day one. With
one truck and 35 minutes of authorized assembly labour overtime, B could
instead finish at 16:35 because placement ends before 16:00. The cost
comparison must account for the
relevant fleet, overtime and second-day charges under the scenario tariffs.

### December 10 deadline experiment and formulation decision

- **[STANDARD] Keep the reviewed physical constraints at minute resolution.**
  A level-priority construction verifies day one for 28 installations and
  delivers a faster full schedule for the 432-module structure. These tests
  identify the starting cut and cargo choices as important for finding a
  schedule. They do not isolate the effect of module identity or minute
  resolution on proving the optimum.
- **[STANDARD] Strengthen necessary conditions in the exact model.** Use
  full-kit cutting releases and the cut, weld, delivery and assembly chain
  for every installation prefix. Price mandatory setup time, equipment
  days, contracts, transport on both sides of the warehouse option, and
  aggregate staffing with core wages across paid days. Use an explicit
  completion deadline for cost under a time limit or for a capped makespan
  run seeded by a verified schedule. See formulation C9e and section 1.6.
- **[STANDARD] Use the day-by-day construction for incumbents.** Consecutive
  levels share a candidate day and manifests follow installation priority.
  The fixed cuts and loads restrict the construction pass. The full replay
  validates its schedules and the exact model may reopen those decisions.
- **[STANDARD] Develop a tighter global certificate.** Test a daily
  CP-SAT relaxation over plate-type quantities, labour and crane capacity,
  truckloads and material balances, with installation progression by
  slice-level. Preserve optimistic same-day flow in the relaxation. Use
  minute-level subproblems for reconstruction, carrying forward line setup,
  inventory, remaining work and vehicle availability. A claimed global
  gap must come from a proved relaxation or valid cuts from subproblem
  infeasibility. Record the effects separately on the incumbent and bound.

### December 10 daily planning pilot

- **[STANDARD] Project the minute model to a daily CP-SAT lower bound.**
  Count cuts by plate type, welds by module type, and installation work by
  type and slice-level. Link credited work and stage starts/completions.
  Require each location's midnight capacity, count trips by allowed
  departure/arrival day pairs and bound fleet workload through empty return.
  Preserve same-day flow. Price line preparation and minimum changes,
  core wages through completion, temporary labour, crane use, and holding.
  The resulting plan can omit physical congestion during the day. The
  projection proof is in the daily planning section of the formulation.
- **[STANDARD] Retain the coupled minute model for reconstruction.**
  Restrict its cut histogram, route/day counts and cargo, endpoint days,
  staff and contracts for the strict attempt. Widen the endpoint days and
  reopen other decisions for repair. Linking the full horizon retains
  partially completed operations, line state, stock and truck occupancy
  without imposing cleared buffers or truck returns at midnight. Only
  independent replay yields a project upper bound. No cuts are generated
  from restricted reconstruction failures.
- **[OPEN QUESTION] Measure whether the daily relaxation materially
  narrows the case-study gap.** Both objectives reached search in the
  25-second smoke run with reduced presolve. The short minute attempts
  produced no new witness. Both global bounds stayed at their analytical
  floors. The benchmark records a separate time to a verified schedule
  and to the configurable global gap. The initial 0.1% target is an
  experimental stopping criterion. The operating data remain synthetic.

### December 10 certified workload bounds and seeded minute repair

- **[STANDARD] Price the minimum equipment workload including overtime.**
  An equipment-day supplies at most its regular minutes at the ordinary
  tariff. A cheaper certificate can either activate additional equipment
  days or pay overtime on the mandatory workload. The lower bound prices
  the cheaper of these options with optimistic equipment rates. Labour's
  two aggregate tariffs now use the same paid project length.
- **[STANDARD] Bound installation-prefix work from production and fleet
  capacity.** Use optimistic truck dispatch and receipt clocks with round
  trips, charge predecessor kits against cutting work available before
  the site cutoff, and reserve remaining assembly work after that cutoff.
  An unfinished operation must retain credited effort, and each placed
  module needs its remaining working time before the level ends. These
  conditions keep same-day transfers and remain valid for all minute
  schedules. The fleet bound increases the exact small return-constrained
  example's floor. The 432-module makespan floor still needs improvement.
- **[STANDARD] Optimize a small minute neighborhood first.** When a
  verified seed meets the deadline, retain its cut and shipment decisions
  and assign their material to the seed's work histories. Retime welds,
  assembly, staff and crane placements in the resulting minute problem.
  Reverify the whole project and feed the best witness to the daily
  master. The strict daily-plan reconstruction still tests different
  logistics decisions. Its feasibility status applies to the specified
  plan only. When a verified seed is unavailable, retain wider day-band
  repair of the daily plan as a fallback.

The following sections document the previous formulation and its assumptions.

## Purpose and scope

Develop a straightforward, deterministic bi-objective CP-SAT model for
prefabricated steel gridshell production and construction. Minimize total
project cost and completion time. Shared scarce resources and paid flexibility
must create real decisions; adding constant cost terms is insufficient.
Glass and simulation are outside scope. Avoid unnecessary variables and
constraints. Arithmetic lower bounds remain useful benchmarks.

## Physical flow and reusable inputs

Plate cutting -> factory welding -> storage/transport -> site assembly.
Support factory -> external warehouse -> site and optional direct factory
-> site. The site start day is the day of the first delivery to the site.
Warehouse use is fully optional; impose
no artificial minimum routing share. Distinguish passing through a location
from overnight storage. Model factory, warehouse, and site storage capacities
and holding costs separately. Preserve transport costs, lead times, and
bounded transport resources, with their exact representation to be reviewed.

Input data must define the number of identical slices, the common ordered
levels and module layout, plate-type quantities, and module volumes. Every
copy of the layout has distinct installation instances. Plate quantities,
the number of slices, demand, and the number of plate types depend on the
input. Historical spreadsheets and loaders retain their old schema.

## Accepted timing decisions

- Daily decisions for staffing, temporary hiring, equipment activation,
  overtime accounting, and holding charges.
- Operational timing in integer minutes where sequencing and simultaneous
  resource use require it; regular working time is 8 hours/day, configurable.
- A module may pass through several stages on the same day if actual
  precedence, travel, and resource availability permit it.
- Welding and assembly may span days. Labour effort is divisible.
- More workers reduce processing duration proportionally, subject to an
  input maximum useful crew size for each module and operation.
- A module's active assembly occupies one eligible crane throughout assembly.
- Assembly may pause overnight. The unfinished module is safely supported,
  and the crane is released during the pause.
- Coordinate labour and equipment working windows and bounded overtime;
  independent daily totals alone do not establish within-day feasibility.

## Competing resources and costs

Welders and assemblers have separate shared labour pools. Choose a core
workforce hired for the whole project, paid regular wages even on idle days.
Allow temporary workers hired daily and bounded overtime at separate rates.
Include a one-time hiring cost and productive-work costs only where they
represent distinct expenses; do not duplicate regular wages.

Derive module welding effort from input coefficients or a small number of
volume classes. Class assignments are precomputed data. Distinguish
person-minutes, elapsed processing minutes, crew size, and per-day availability.
Apply the same dimensional care to assembly effort and crew limits.

Cutting lines have daily activation/fixed cost and applicable variable and
overtime costs. Each line can cut multiple plate types per day. Switching
between types consumes input setup minutes (approximately 15-20 minutes;
numerical values not finalized), with no separate switching cost. Each line
retains its last setup across days, including idle days. Explicit line
sequencing is required. Initial setup state/preparation is an input.

Crane count may be fixed by configuration or chosen within an input upper
bound. Distinguish contracted/available cranes from daily active cranes.
Include applicable contracting, daily fixed, operating, and overtime costs.
Capacity is maximum module volume per lift, not daily lifted volume.
Do not silently substitute weight/radius capacity for this chosen abstraction.
Daily throughput follows assembly duration, crews, and crane working time.
Include justified level effects in assembly requirements; do not double-count
an extra lift duration already included in assembly occupancy.

Storage has location-specific volume limits and holding costs. Transport
routes have separate costs and availability. Cheaper warehouse storage can
justify early production, but some solutions may legitimately bypass it.

## Slice construction options

- Sequential: finish all assembly in one slice before starting the next.
- Parallel: allow overlapping slices, retaining level precedence within each.
- Both policies share the same crane and assembler pools; parallel mode
  does not create additional resources.
- The input supplies the slice order for sequential mode. Precedence links
  follow that order and the common order of levels.

## Proposed solution and verification plan

Proposed Pareto method: minimize cost for a series of completion-time limits,
then minimize completion time to resolve equal-cost ties. Keep objectives
separate and report solver status, incumbent, bound, and limits honestly.

Before full-scale solving, use small discriminating examples to verify
same-day precedence, overnight continuation/release, setup carryover, storage
and routing, crew limits, and competition for cranes and assemblers. Show
whether overtime, temporary workers, and additional cranes actually buy
earlier completion. More constraints do not guarantee a nontrivial frontier.

## Decisions confirmed during formulation review (2026-12-04)

- Each module's welding and assembly operation has at most one continuous
  segment per active day, with one constant crew during that segment. Crew
  changes between days are permitted. This supports a compact exact
  interval representation rather than minute-indexed assignments.
- Core staff are paid on every calendar day from the fixed project origin
  through completion, including idle days. Completion exactly at midnight
  does not incur the following day's wages.
- Storage capacities apply at all times, with overnight holding charges.
- Multiple indivisible modules may share a truck, subject to the minimum
  and maximum total volume of each trip. The user rejected the proposed
  single-module trip interpretation; consolidation is required.

## Decisions from the annotated review (2026-12-05)

- Define the bill of materials, volumes, effort and useful crew limits by
  type. Distinguish material differences in the type data. Weld and assemble
  installation instances where concurrent work and precedence depend on
  them. Equal types are interchangeable in stock and transport.
- All lines can cut every type. Use one cut duration, one changeover time
  and one setup time for an unprepared line. The setting carries through
  idle time. Ordered cutting positions supersede piece-to-module matching
  and the pairwise cutting sequence.
- Use identical trucks with common minimum and maximum loads, and a
  dedicated pool per route. A trip occupies a truck from loading through
  empty return to its route origin. This supersedes the physical-vehicle,
  depot positioning and eligibility scheme.
- Site start is the day of the first delivery, timed at unloading
  completion. The user confirmed that there is no fixed handover time.
  This supersedes the earlier assumed access and direct-departure gates.
- Use aggregate stock by type and occupied volume by location, with
  all-time capacity and midnight holding. This supersedes per-object
  storage records. Keep minimum trip loads strict.
- Use level boundaries for precedence, plus any explicit module
  dependencies in the input. Contract, per-lift volume and calendar
  determine crane assignment. The separate eligibility flag is removed.

## Operating assumptions in the revision

- Withdraw a full plate kit at first welding start. Factory plates and full
  module footprints share capacity, including work in progress. Supported
  unfinished modules occupy site space. A suitable crane can change on a
  later active day.
- Setup and the cut it precedes fit in the same day. Each line has an input
  initial setting. Raw stock is available. Nesting, scrap, rework, separate
  workstations and handling resources are outside the formulation.
- Load only after the entire load is ready. Preserve the origin's occupied
  space until departure. A truck serves one route on each trip. Stores
  start empty.
- Finish each level before its successor in that slice.
  Sequential mode also finishes the preceding slice first.

## Work after formulation review

Supply the real project origin, resource calendars and overtime,
route capacities and lead times, initial line settings, exact units, and
engineering data for productivity, volumes, crew limits, capacity and costs.
Check small schedules for same-day transfer, overnight continuation and crane
release, setup carryover, warehouse bypass and forwarding, strict trip loads,
and within-day stock peaks. Measure runtime before claiming a speed gain.

The revised specification is in `formulation/main.tex` and `formulation/main.pdf`.
The original markup is preserved in `formulation/main-annotated.pdf`.
The [formulation review log](FORMULATION_REVIEW_LOG.md) records the changes
applied after the latest review.

## Decisions from the formulation walkthrough (2026-12-08)

These decisions supersede the earlier full-segment crane occupancy,
initial line setting inputs, strict minimum truckload, route calendar,
origin volume release at departure, and module-specific precedence.

- Inspect module volumes and installation levels before selecting volume
  bands and calibrating times. Use level-by-volume matrices for crane
  placement minutes and total assembly effort. Use volume bands for
  welding effort and volume band and operation for useful crew limits.
- Some levels need no crane. When required, one crane places a module at
  the start of its first assembly segment. The same assembly crew performs
  placement and the remaining work that day. Count its effort once. The
  crane is released after placement.
- Daily shifts repeat, with a common cutting-line window and a daily
  temporary staffing cap constant across days for each operation. Each
  cutting line starts unprepared and carries its setting through idle time.
- Precompute trip loading-start domains so factory loading fits the regular
  cutting-line shift and site unloading fits the regular assembly shift.
  The warehouse is open at all hours and travel and empty return have no
  shift restriction. Charge each trip, require a nonempty load, and apply
  only the maximum cargo volume. Release origin storage at loading start.
- Use one ordered level set shared by all identical slices. Each slice
  repeats the same arrangement and counts of module types at each level.
  Track level finish boundaries per slice. Sequential mode links the last
  level of a slice to the first level of the next slice. Omit individual
  module-to-module precedence.

## Implementation decisions (2026-12-08)

- Use the existing raw Excel workbooks for the structural data and separate
  fillable Excel files for production and assembly, and for transport and
  storage. Validate and normalize all inputs before building CP-SAT.
- Start with `dummy_scale_M2_P4_L2.xlsx` and synthetic parameters. Run cost
  minimization and completion-time minimization independently on the same
  data. The earlier proposed deadline sweep is deferred.
- Set the objective, slice policy and solver controls in the notebook.
  Save each run in a new folder with inputs, notebook snapshot, raw solver
  log, progress CSV, schedule tables, independent checks and plots.
- Establish an unhinted baseline. Revalidate any future bounds or hints
  against the reviewed assumptions before using them on the case study.

- For the real-structure test with synthetic inputs, use sequential slices,
  require placement on levels 3–11, and allow either transport path. Test
  storage capacities are 5, 20, and 10 m³ at the factory, warehouse, and
  site respectively. Warehouse holding costs are below both alternatives.
- Test the full structure using a restricted candidate set with fixed
  cut times, cargo membership, and one day per slice-level. Matched kit
  and cargo intervals enforce the reviewed minute-level inventory
  semantics for this candidate set. A feasibility-checked starting schedule
  is supplied on retries. Record the scope so the resulting solver bounds
  cannot be mistaken for bounds on the unrestricted formulation.

## Compact exact CP-SAT encoding

The case-study full runs use the same physical rules and allow the same
choices as the reviewed formulation. The following code encodings replace
the dense candidate and inventory representations:

- **Cutting.** Concatenate all used cuts in line order, then by start
  minute on each line. An arbitrary C5 schedule can be mapped to this
  ordering, and splitting the sequence by line and day recovers its used
  positions. Adjacent settings retain the same setup and changeover rules.
- **Transport.** For each route, order the carried modules by trip. A trip
  group has one truck interval, a bounded running cargo volume, and a
  shared loading start. Any collection of used trips can be arranged this
  way. Both routes remain available to each module.
- **Inventory.** Match interchangeable plate copies to kits and same-type
  modules to installations. Every feasible type stock history admits such
  a matching by consuming available copies in event order. The interval
  volumes then reproduce the minute-level C10 stock changes.
- **Holding.** For an event at minute (m), the number of applicable
  midnights is the number of project days minus the integer quotient of
  `max(0, m - 1)` by the minutes per day. Applying that weight to each
  signed stock change reproduces the total C11 holding charge. The
  checker still computes the individual midnight stock balances.
- **Crane.** Reserve each placement once, using the day of its first
  assembly segment. Charge a crane-day fee exactly when at least one
  placement uses that crane on that day.

## Full-model solve protocol

- Retain the unhinted December 9 runs as the baseline. Use the independently
  verified restricted schedules as feasible starting points. Translate
  plate and shipment matches, complete the assignments with fixed hints
  in a separate CP-SAT solve, and independently check the completed schedule
  before passing it to unrestricted optimization.
- Add redundant daily labour workload limits, a makespan lower bound from
  assembly shift capacity and the level chains, and a cost lower bound from
  mandatory cutting, site deliveries, worker-days and crane placement.
  These bounds preserve the reviewed feasible schedules.
- Compare CP-SAT worker counts with equal optimization settings and record
  both the incumbent and lower-bound trajectories. Model construction and
  seed completion have separate timings. The optimization timer includes
  internal presolve.
- In the full encoding, derive calendar-aware work releases from minimum
  cut and welding times, shipment calendars and the assembly chains.
  Propagate deadlines backward from the project horizon through assembly
  and the same shipment calendars. Intersect these windows with each
  working shift before creating optional segments. Consider both routes
  and use only implied bounds for either objective.
- For the separate makespan diagnostic, solve the assembly projection
  with the original labour, crane, and level constraints and optimistic
  material releases. Whole-project schedules project into this model.
  An independently verified assembly-only witness may cap the relaxation
  at its incumbent. Both encodings strengthen the time bound by limiting
  the rate at which each level can start additional crane-placed modules.
- For schedule improvement, start from a verified full incumbent and
  retime its most recently completed slice-levels and the associated
  upstream activity. Preserve the cut order, route and cargo decisions,
  core staffing and crane contracts. Check each candidate with the full
  independent verifier and keep its reported bound scoped to the
  neighborhood.

## From the test instance to an engineering case

The 24-day calendar belongs to the synthetic solver test. The
engineering case needs calibrated work durations, rates, resource
availability, shifts and logistics inputs, and a planning horizon that
covers credible schedules. Report project dates or days and retain the
within-shift precision required to establish resource feasibility.
Benchmark scaling with increasing horizons before running the full
engineering case. The objectives remain completion time and cost.
