## Question

Can integer-volume copies load with existing verification rates while
preserving the previously tested small-instance data?

## Interpretation

All six books passed read-back and original hash checks. The 4, 6, 8,
10, 12 and 14 installation copies had 4, 6, 2, 12, 18 and 27 cell edits
respectively. The four, six and ten cases gave exact normalized instance
equality. See manifest.json for the full audit. This preparation step
did not solve an objective.

## Decision

Reuse the four and six proofs. Apply new bounds only to the derived
inputs and matched verification parameters. Preserve the original data.
