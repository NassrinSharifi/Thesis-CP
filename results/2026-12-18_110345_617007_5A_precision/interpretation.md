# 5A · Synthetic precision gate

## Question

Can the existing exact loader and CP-SAT model use the unmodified
8, 12 and 14 installation L2 structures with verification parameters?
Test model validation before committing to a search. Preserve raw inputs.

## Interpretation

The 1 mm³ and 0.5 mm³ input scales failed. Finer parameter copies in
this folder change only Project C2 and D2. The latter is the volume
quantum divided by 10^9 to preserve the holding rate. No search ran.

| Installations | Workbook | Volume quantum in mm³ | Outcome |
|---|---|---:|---|
| 8 | dummy_scale_M4_P6_L2 | 10^-7 | CP-SAT validation reported possible integer overflow in a linear constraint |
| 12 | dummy_scale_M6_P8_L2 | 10^-10 | Integer conversion failed during model construction |
| 14 | dummy_scale_M7_P10_L2 | 10^-10 | Integer conversion failed during model construction |

These are representation failures. No infeasibility proof, bound or
solver gap exists for these attempts. This was a static input check.
The original data are unchanged. The earlier half-unit trial workbook
is stored with the 4A notes. No solver, worker or seed was involved.
Static check time and peak memory were not instrumented.

### Why rounding merits an explicit decision

Enumeration of module quantities from zero through multiplicity found
no changes for module-only truck or storage limits at the tested sizes.
Factory stock also includes plates. For the 14-installation workbook,
consider one M3, two M4 and one M5 at the factory and the following
loose plates. These are available from the other modules' requirements.
Volumes below are in mm³ from decimal workbook values and 3 mm thickness.

| Type | Quantity | Unit volume |
|---|---:|---:|
| P-6 | 5 | 1099999.9999999998 |
| P-2 | 4 | 2166666.6666666666 |
| P-8 | 2 | 566666.6666666667 |
| P-1 | 2 | 2433333.3333333333 |
| P-3 | 2 | 1899999.9999999999 |
| P-0 | 1 | 2700000 |

The exact modules total 1973333333.3333332 and the plates total
26666666.6666666652. Their sum is 1999999999.9999998652, below the
2000000000 limit. Rounding each item to whole mm³ produces 1973333333
plus 26666668, exceeding capacity by 1 mm³. This is a capacity predicate
example. Reachability in a full minute schedule and impact on the optimum
have not been established.

## Decision

Choose a consistent benchmark definition before comparing sizes. Prefer
separate derived synthetic fixtures on an explicit integer grid with
documented deviations and input hashes, keeping originals immutable.
Alternatively preserve every recorded decimal and develop a separate
exact representation with checked bounds. Do not relax the loader
silently. Keep the reviewed 432 workbooks independent of this decision.
