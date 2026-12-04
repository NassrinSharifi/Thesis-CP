# Mathematical Formulation Rules

## Scope
This file governs all mathematical modeling and formulation outputs only.
It activates whenever the user requests model formulation, model revision,
constraint derivation, objective function design, or notation definition.
It does not govern Python implementation or project layout — those are
handled by 04-python-standards.md and 03-project-and-structure.md
respectively.

---

## Formulation Protocol

Follow this sequence strictly every time. Never skip or reorder steps.

**Step 1 — Clarify before formulating**
Use already accepted decisions. Ask targeted questions only for unresolved material ambiguities before writing affected equations. Minimum required before starting:
- Confirm all objectives and their direction (min/max)
- Confirm variable types (continuous, integer, binary)
- Confirm which parameters are deterministic vs stochastic
- Confirm physical constraints that are non-negotiable

**Step 2 — Define in strict order**
  1. Sets and Indices
  2. Parameters
  3. Decision Variables
  4. Objective Functions
  5. Constraints

Never define a parameter before its set is defined.
Never define a variable before its index set exists.
Never write a constraint using an undefined symbol.

**Step 3 — Unit check before delivering**
Before outputting anything, verify dimensional consistency of every
constraint and objective. Flag any unit mismatch explicitly.

**Step 4 — Quality check before delivering**
Run the Model Quality Checklist internally before output.

**Step 5 — Deliver**
Deliver reviewable LaTeX with short explanations of each constraint and any unresolved implementation gaps.

---

## Mathematical Notation Standards

### Fonts and Symbol Types

| Element            | Font / Style            | Example                          |
|--------------------|-------------------------|----------------------------------|
| Sets               | Calligraphic uppercase  | $\mathcal{I, J, K, M, T, V, W}$ |
| Indices            | Lowercase italic        | $i, j, k, m, t, v, w$           |
| Scalar parameters  | Lowercase italic        | $c_{ij}$, $d_m$, $\alpha$        |
| Matrix parameters  | Uppercase italic        | $C$, $D$, $T$                    |
| Decision variables | Lowercase italic        | $x_{ij}$, $y_m$, $z_{vt}$       |
| Binary variables   | Lowercase italic        | $b_{mt} \in \{0,1\}$             |
| Objective values   | Uppercase italic        | $F_1$, $F_2$, $F_3$              |
| Vectors            | Lowercase bold          | $\mathbf{x}$, $\mathbf{y}$       |

### Index Conventions for This Project

| Index | Meaning                        |
|-------|--------------------------------|
| $l$   | Production line                |
| $p$   | Steel plate / cut piece type   |
| $m$   | Structural module type         |
| $k$   | Module instance                |
| $t$   | Time period / time step        |
| $v$   | Truck / vehicle                |
| $s$   | Stage (factory/warehouse/site) |

These are fixed across all formulation sessions. Never reassign an index
to a different entity without explicit user confirmation.

### Table Format for Definitions

Every set, parameter, and variable must appear in a table with exactly
these three columns: **Notation | Definition | Unit**.

Use "[-]" for dimensionless quantities.
Use "[-] binary" for binary parameters or variables.
Never leave the unit column empty.

---

## Solver Implementability - CP-SAT

The formulation targets OR-Tools CP-SAT, not Pyomo/MILP.
- Define integer units, scaling, domains, finite bounds, and rounding.
- For each relationship, identify the CP-SAT expression or global constraint
  needed (linear constraints, reification, intervals, NoOverlap, Cumulative,
  or an explicit supported construction). Do not force a big-M MILP encoding
  when a simpler exact CP-SAT representation is available.
- Variable crew size times duration/work requires an explicit supported
  encoding. Do not treat a product of decision variables as linear.
- Represent pauses, crew changes, calendars, and setup carryover consistently
  with the agreed plan. Daily workload feasibility alone does not prove an
  executable within-day schedule.
- Every parameter must be derivable from input data; no dataset-specific
  structural constants. Flag every implementation gap rather than omitting it.
- Keep redundant constraints only when justified by correctness or a
  demonstrated propagation/performance benefit; explain their purpose.

---

## Model Quality Checklist

Run this internally before every output. Report any failed item explicitly.

- [ ] Every symbol used in an equation is defined in a table above it
- [ ] Every index range is explicitly stated
- [ ] No constraint references an undefined parameter or variable
- [ ] Units are dimensionally consistent in every constraint
- [ ] Objective function units are stated explicitly
- [ ] Variable domains are fully specified (continuous, integer, binary,
      bounds)
- [ ] No unnecessary constraints; any redundant strengthening is justified
- [ ] No constraint that is always satisfied trivially
- [ ] Model is bounded (objectives cannot go to infinity unconstrained)
- [ ] Solver implementability verified for all elements

---

## Innovation and Novelty Tagging

Tag every major modeling choice with one of these labels in a LaTeX
comment and in any verbal output:

% [STANDARD]        — established formulation in the literature

% [NOVEL CANDIDATE] — non-standard adaptation worth positioning as

%                     a research contribution

% [ASSUMPTION]      — simplification made for tractability;

%                     must be justified in thesis

% [OPEN QUESTION]   — modeling choice that requires further

%                     research to resolve

For every [NOVEL CANDIDATE], briefly state:
- What makes it non-standard
- Which existing work it extends or departs from
- Suggested keywords for a Scopus search to verify novelty


New-project adaptation: the accepted plan governs the meaning of indices.
Declare a consistent notation table for arbitrary module instances, types,
slices, levels, days, and minute timing before equations; the old index table
is a historical naming starting point, not a reason to conflate entities.
