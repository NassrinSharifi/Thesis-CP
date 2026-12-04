# Agreed CP-SAT modeling plan

Date: 2026-12-04. Status: planning decisions accepted by the user;
mathematical review draft written in `formulation/main.tex`. Implementation
remains gated on the user's formulation review.

## Purpose and scope

Develop a straightforward, deterministic bi-objective CP-SAT model for
prefabricated steel gridshell production and construction. Minimize total
project cost and completion time. Shared scarce resources and paid flexibility
must create real decisions; adding constant cost terms is insufficient.
Glass and simulation are outside scope. Avoid unnecessary variables and
constraints. Arithmetic lower bounds remain useful benchmarks.

## Physical flow and reusable inputs

Plate cutting -> factory welding -> storage/transport -> site assembly.
Support factory -> external warehouse -> site, and optional factory -> site
after an exogenous site-handover date. Warehouse use is fully optional; impose
no artificial minimum routing share. Distinguish passing through a location
from overnight storage. Model factory, warehouse, and site storage capacities
and holding costs separately. Preserve transport costs, lead times, and
bounded transport resources, with their exact representation to be reviewed.

Input data must define arbitrary module instances, plate-type quantities,
module volumes, levels, slice membership, and generic assembly predecessors.
Do not assume four plates per module, identical slices, two slices, fixed
demand, or a fixed number of plate types. Historical spreadsheets and loaders
retain their old schema and do not satisfy this generality automatically.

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
- Slice order and predecessor relations come from input data.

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

## Representation in the mathematical review draft

Daily optional intervals use integer-minute endpoints. A bounded integer
crew multiplied by interval duration gives exact person-minute effort.
Variable-demand Cumulative constraints enforce shared labour feasibility
throughout each day; crane copies of assembly intervals enforce eligibility,
calendars and non-overlap. Cutting uses individual input-required pieces and
a line sequence including its initial setup, with setup state retained over
idle days. Consolidated route-pure trips explicitly assign whole modules to
bounded physical vehicles, with minimum/maximum loads and return occupancy.
Storage intervals enforce all-time capacities; midnight indicators determine
holding charges. These are specified constructions, not implemented features.

## Provisional assumptions requiring formulation review

The draft makes the following choices explicit rather than treating them
as accepted engineering requirements:

- Full plate kits are consumed at first welding start. Factory plates and
  module footprints share a capacity; full module footprints include welding
  work in progress and supported unfinished assembly at the site.
- Each daily assembly segment uses one eligible crane, with possible
  reassignment on a later active day and no reservation overnight.
- Setup plus a single piece's cutting is one uninterrupted within-day block.
  Setup cannot be prepared in advance on a separate day.
- Each consolidated trip serves one route and returns to its vehicle's
  specified depot. Positioning, loading, delivery/unloading and return are
  explicit input durations; cargo must be ready before loading. Eligibility
  can represent shared or separate fleets. Minimum loads are strict unless
  a later reviewed exception is added.
- All lower installation levels in a slice finish before a higher level
  starts. Generic predecessor edges may add restrictions. Review whether
  local support predecessors should replace this strong level policy.
- Raw steel is available, without separate nesting, scrap, rework,
  workstation, loading-dock or handling-crew constraints.

No new engineering values are approved by these provisional choices.

## Technical details and input data still to review

These are specification tasks, not unanswered approvals:
- Review the provisional physical assumptions listed above; daily segment,
  payroll, all-time capacity and consolidated-trip choices are now resolved.
- Supply initial cutting setup states, resource calendars, bounded overtime,
  and the fixed paid-project time origin/site handover in real calendar terms.
- Supply vehicle depots, trip calendars, fleet eligibility, positioning,
  loading, delivery/unloading and return times, plus minimum-load policy.
- Numeric effort/volume classes, crew limits, crane capacities, and all costs.
  Historical case-study parameters remain placeholders.
- Integer units and rounding that preserve feasibility without excessive scale.

## Next deliverable and implementation boundary

The reviewable mathematical formulation is now in `formulation/main.tex`
and its compiled `main.pdf`: assumptions, units, arbitrary sets, bounded
variables, both objectives, and twenty constraint groups with CP-SAT
representations. Obtain the user's review before implementing the revised
model. No optimization model/solver code or optimization runs are authorized
at this phase. Document compilation and visual inspection are permitted.
