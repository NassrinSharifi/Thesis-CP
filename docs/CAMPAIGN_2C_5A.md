# Campaign record · 18 December 2026

Follow the [roadmap](GAP_CLOSURE_PLAN.md). The researcher approved Option A.
The [derived inputs](../data/derived/verification_mm3/README.md) resolve
the [precision decision](../results/2026-12-18_110345_617007_5A_precision/interpretation.md).

## 5A multi-day continuation

The researcher authorized horizon extensions. See the
[multi-day verification](MULTIDAY_VERIFICATION.md) for the new results.

## Earlier 5A calendar decision

The eight-installation [time run](../results/2026-12-18_112053_158242_dummy_scale_M4_P6_L2_makespan/interpretation.md)
proved Day 1, with minute bounds 576–601. Its cost of 249 improves upon
the [cost search](../results/2026-12-18_112133_872337_dummy_scale_M4_P6_L2_cost/interpretation.md)
incumbent of 257. Search began after 0.74 s. The [calendar screen](../results/2026-12-18_112332_045942_5A_calendar/interpretation.md)
raises the floor from 146 to 176. The 29.32% gap remains open. The
single-welder branch of notebook 23 is impossible here. Prioritize
two-worker kit release and delivery bounds before scaling cost.

Twelve and fourteen cannot meet the one-day site receiving cutoff.
Preserve these controls. Proposed separate two-day variant changes
only the horizon. Test feasibility before claiming two days sufficient.
Keep one- and two-day cost intervals separate. No server readiness claim.

## Run index

| Stage | Result |
|---|---|
| [2C](../results/2026-12-18_105328_703681_2C_dispatch/interpretation.md) | One batch per type, opening-day trips shifted 27 min. Verified historical total 111,561,883.643756 Toman. |
| [2D](../results/2026-12-18_105346_713987_2D_dispatch/interpretation.md) | Same rule preserved the four-installation optimum. It assumes opening-day cutting and single-segment welding. |
| [2E](../results/2026-12-18_105523_097172_2E_audit/interpretation.md) | Large-item count bound tied the existing floor. |
| [3A](../results/2026-12-18_105528_813085_3A_audit/interpretation.md) and [3B](../results/2026-12-18_105534_241261_3B_audit/interpretation.md) | 102 person-minutes short even with perfect supply through Day 3. No two-day move can remove Day 4 under this roster. |
| [3C](../results/2026-12-18_105537_542462_3C_audit/interpretation.md) | Existing supply floor 769 dominates 646. No placement gain. A free-staffing historical deadline search remains open. |
| [4A](../results/2026-12-18_105608_4A_projection/interpretation.md) | Conditional projection argument, excluding optional checkpoints. |
| 4B [time](../results/2026-12-18_105801_582648_dummy_scale_M2_P4_L2_makespan/interpretation.md) and [cost](../results/2026-12-18_105817_227837_dummy_scale_M2_P4_L2_cost/interpretation.md) | Reference rerun 553 and 88. No new encoding adopted. Integration and larger validation pending. |
| 5A [time](../results/2026-12-18_105829_859774_dummy_scale_M3_P4_L2_makespan/interpretation.md) and [cost](../results/2026-12-18_105911_978969_dummy_scale_M3_P4_L2_cost/interpretation.md) | Six installations. Day 1 proved. Minute interval 558–575. Search started at 0.33 s. Cost 113–140 after 30 s. |
| [Frontier limit](../results/2026-12-18_110152_386213_5A_prefix/interpretation.md), [compressed](../results/2026-12-18_110234_553677_5A_prefix/interpretation.md), [warehouse bound](../results/2026-12-18_110252_010211_5A_prefix/interpretation.md), [replay](../results/2026-12-18_110324_946902_5A_manifest/interpretation.md) | Cost bounds meet at 132. Earlier compressed record named the welding completion vector both release and welded. Only the latter meaning is correct. |

## Six-installation proof details

For the verification scenario, the baseline is 55 for cutting, 20 for
labour, 11 for the crane and 27 for three direct trips. All terms use
the minimum applicable rates. Both labour pools fit regular capacity
in aggregate. Hiring a second person in either adds at least 22.
One temporary alone cannot improve on one core worker.

With one worker per pool, count cuts by type. To start k welds requires
at least the sum of the k smallest requirements separately per type.
For each cut prefix compute the first time each such threshold can be
met without idle time. A single welder cannot finish the kth weld before
the later of that time and the previous completion plus the minimum
effort applied to that later time. In symbols, W(k) = max(R(k), W(k−1))
+ minimum welding effort. At identical counts and last setting, fewer
changes and no later W(k) for every reached k dominate the alternative.
Any continuation can be appended at no greater time or cost. This is
dominance in the optimistic relaxation only. Pruning partial extra cost
above the verified incumbent cannot remove a better schedule.

Enumerate ordered direct cargo counts subject to volume. After j loads
the next arrival must respect the direct truck cycle and all welding
needed for the cumulative manifest. Just before each arrival at most the
previously delivered prefix of levels plus available units of the next
level can have received assembly work. All remaining units require at
least their minimum effort after that arrival. Charge only unavoidable
assembly overtime. The direct minimum bound is 132. The 9 changes
include 6 beyond the initial 3. Four trips cost 9 extra. Four overtime
minutes cost 4 extra. Thus 113 + 6 + 9 + 4 = 132.

Any warehouse use requires both legs. Each side needs at least three
trips counting direct deliveries. With fixed route prices 13, 13 and
9, at least 17 extra is unavoidable. The same prefix enumeration gives
at least two further units for changes and assembly overtime even if
all assembly can start at the first optimistic delivery. Hence 132
also bounds this branch. Replay attained 132 with completion at 10:04.
These arguments apply to the stated one-day assumptions. The enumerator
is a small-instance diagnostic and has no scalability claim.

## Reproduction

Use the repository root and MS_Thesis environment. Each notebook runs
in a fresh kernel. Notebook 20 defaults to 2C. For 2D set stage to 2D
and control to the original 1A.2 folder. Notebook 21 takes phase 2E, 3A,
3B or 3C. Notebook 22 takes workbook and goal (makespan or cost).
Notebooks 23 and 24 default to the six-installation control and final
prefix record. The notebook copies in run folders preserve earlier
versions. Review interpretation files before reusing any bounds.
