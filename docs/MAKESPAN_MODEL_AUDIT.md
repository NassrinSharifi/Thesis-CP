# Reviewed 432-module makespan model audit

The unrestricted model uses 381,496 variables and 527,376 constraints at
the 51,411-minute cap. Counting the additions to the CP-SAT model at each
builder call gives the following breakdown. The two constraints added
by the benchmark cap the objective between the known lower and upper bounds.

| Builder | Variables | Constraints | Main source |
|---|---:|---:|---|
| Welding and assembly | 204,798 | 258,520 | Optional segments for each module and eligible day, crew and duration products, final crew selection and overtime pricing |
| Cutting | 84,925 | 115,382 | Individual cuts, line and setup choices, and the permutation matching cuts to kit slots |
| Transport | 76,897 | 135,112 | A full set of cargo slots for each enabled route, route choices and manifest permutation networks |
| Stock and holding | 12,531 | 13,398 | Material occupancy intervals and midnight holding |
| Cranes | 2,321 | 4,522 | Placement intervals, contracts, usage and tariffs |
| Installation order | 23 | 438 | Boundaries between successive levels |
| Finish variable, analytical floors and benchmark limits | 1 | 4 | Makespan and cost floors and benchmark caps |

Most of the model sits in the first three blocks. The full makespan builder
also constructs the cost machinery so it can price every executable
incumbent. Tariff arithmetic that does not determine feasibility can be
deferred to independent replay in a dedicated makespan model. Product
variables for crew times duration remain necessary for the current
variable-crew work rules. Replacing the daily segments with one interval
per operation would require a different rule for overnight pauses and
crew changes.

The full daily master builds 203,090 variables and 225,311 constraints.
It retains cargo by type and day arc and installation cohorts by
slice, level and type. Those indices explain much of its size. Its
within-day timing remains optimistic. A daily candidate moves the
project upper bound only after a minute schedule passes independent
replay. The saved 180-second daily trial found 50,977 relaxed minutes
and its selected plan failed strict reconstruction.

The unrestricted run's hint specified 140,227 of 381,496 variables.
The presolved model grew to 410,786. The first solver solution
matched the existing 51,411-minute verified witness. The live history
contains neither a better witness nor a bound above 23,703 minutes.
More workers could change the search portfolio. They would still
receive the same work, cutting and transport representations.

## Smaller solve scopes

The capped assembly relaxation retains site staffing, shifts, cranes,
placement and level order with optimistic upstream releases. At 23,703
minutes it built 7,354 variables and 12,300 constraints and proved
infeasibility in 13.33 solver seconds. Every feasible full timetable by
that deadline would satisfy the relaxation, so the project lower bound
is at least 23,704 minutes. Extending the cap to the end of day 17 built
9,924 variables and returned `UNKNOWN` within 120 solver seconds.
The current makespan upper bound remains 51,411 minutes.
[Certificate](../results/2026-12-11_211952_949196_compact_makespan_certificate/summary.json)

The full-routing tail replaces the suffix trip plan with fresh C7–C8
decisions. It retains the cut order and kit assignment, carries line
setup and payroll across a clean boundary, and lets the solver choose
direct or warehouse routing, trip counts, manifests and work timing.
The model omits the completed prefix from the solve, then splices and
replays the whole schedule. A tail with those fixed decisions can
improve the project incumbent when replay succeeds. Its local
infeasibility does not establish project infeasibility.

For a smaller **global** model, use a master that carries cumulative
work and flow across installation prefixes and keep individual plate
and cargo identities in detailed windows. A useful first version
must preserve integer module counts, actual calendar capacity, and
valid carryover of inventory, line settings, unfinished work and
vehicles. An infeasible subproblem can strengthen the master only
when the exclusion holds for every boundary state the cut represents.
Until those guarantees are in place, report the compact deadline
certificate and full replayed schedules as separate evidence.
