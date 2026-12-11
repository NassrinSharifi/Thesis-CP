# Input data

`raw/` holds the original case-study and scaling workbooks. The loader reads
`Steel Plates` and `Modules (for a half)` without writing to either sheet. It
counts every populated `edge …` reference and derives the number of repeated
slices from full-structure counts divided by counts in the shared layout.

The two case-study workbooks in `parameters/` contain synthetic values in
Toman for a test on the real structure. Fill in copies for an engineering run:

- `production_assembly.xlsx` covers the project dates and time horizon,
  plate thickness, units, workforce, equipment, volume bands, and assembly
  requirements. Shift times are integer minutes from midnight.
- `transport_storage.xlsx` covers dedicated route fleets, handling and road
  times, truck capacity, trip charges, and storage capacities and rates.

The templates open on an Instructions sheet. Leave unused crane rows blank.
Set the placement duration to zero for a level and volume band that needs
no crane. Other bands on the same level may have a positive duration. Use zero trucks to
disable a route. Volume bands are lower inclusive and upper exclusive.
Add assembly rows for every installed level and volume-band combination used
by the selected structure. All cost coefficients must be whole currency
quanta, including the holding rate multiplied by one volume quantum.
The loader uses the geometry and the supplied plate thickness to derive
plate volumes in integer volume quanta.

The case-study test uses 5 m³ at the factory, 20 m³ at the warehouse and
10 m³ at the site. Their respective holding rates are 30,000, 6,000 and
14,000 Toman/m³/night. Both cranes have a 1.25 m³ volume limit, above the
largest module (1.102007685 m³). Levels 0–2 are crane-free. The thickness
assumption is carried over from `archive/rev3/data/cp_parameters.json`.
The other operating and economic inputs are synthetic.

The [parameter review](parameters/review/README.md) tracks the new case
assumptions in working copies and identifies inputs awaiting approval.

`parameters/verification/` contains filled **synthetic** inputs for
`dummy_scale_M2_P4_L2.xlsx`. These inputs verify implementation and have
no engineering interpretation. Source migration hashes are recorded in
`docs/migration_manifest.json`. Every run saves its own workbook snapshots.
