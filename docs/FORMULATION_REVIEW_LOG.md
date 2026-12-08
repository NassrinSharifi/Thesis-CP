# Formulation review log

This log records changes agreed in the completed review and applied to the [model PDF](../formulation/main.pdf) and its LaTeX source.

## Applied changes

1. **Slices and levels (§1.1 and C9).** Remove “occupied” wherever it qualifies a slice or level in the formulation, including the set definitions, precedence sets, and assembly precedence explanation. Every slice has levels and modules, and every level has modules.
2. **Identical repeated slices (§1.1 and C9).** Each slice repeats the same physical layout, with the same ordered levels and the same arrangement and counts of module types at each level. Use one common ordered set of levels $\mathcal{Y}$ across all slices and remove the separate level sets $\mathcal{Y}_{\xi}$. Keep module instances and level finish boundaries indexed by slice so each copy can have its own schedule. Use the common level order for within-slice precedence and, in sequential mode, link the last level of each slice to the first level of the next. The number of slices comes from the input. This decision supersedes the earlier assumption that slices could have different layouts.
