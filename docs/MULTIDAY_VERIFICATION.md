# Multi-day synthetic verification

The researcher authorized extra verification days as needed. Each run
copies the verification parameters and sets only the horizon. Original
workbooks remain unchanged. The [roadmap](GAP_CLOSURE_PLAN.md) governs
the order. These costs are synthetic workbook units. The 432-installation
case has separate calendars, tariffs, staffing and equipment.

## What the bounds establish

| Installations | Earliest day | Flexible cost lower | Verified upper | Finish of upper | Gap |
|---:|---:|---:|---:|---|---:|
| 4 | 1 | 88 | [88](../results/2026-12-18_114414_153507_5A_4x2d/interpretation.md) | Day 1 09:56 | 0% |
| 6 | 1 | [129.21](../results/2026-12-18_114431_521295_5A_stock_bound/interpretation.md) | [129.21](../results/2026-12-18_114406_935204_5A_6x2d_carry/interpretation.md) | Day 2 09:49 | 0% |
| 8 | 1 | [162.705253333](../results/2026-12-18_113051_284200_5A_stock_bound/interpretation.md) | [162.705253333](../results/2026-12-18_112943_950860_5A_8x2d/interpretation.md) | Day 2 09:37 | 0% |
| 10 | 1 | [189.8031](../results/2026-12-18_113623_782987_5A_stock_bound/interpretation.md) | [189.8031](../results/2026-12-18_113557_371151_5A_10x2d_carry/interpretation.md) | Day 2 09:49 | 0% |
| 12 | 2 | 220 | [229.699942857](../results/2026-12-18_114014_828844_5A_12x2d_advance/interpretation.md) | Day 2 09:59 | 4.22% |
| 14 | 2 | 258 | [279.160133333](../results/2026-12-18_114050_266100_5A_14x3d_balance/interpretation.md) | Day 3 09:49 | 7.58% |

The table uses analytical floors independent of the daily aggregation
for 12 and 14. For 12, accepting the shared daily relaxation assumptions
raises the two-day floor to 220.965999999 and narrows the gap to 3.80%.
Larger durations cost at least 236. The [duration audit](../results/2026-12-18_114437_974870_5A_horizon/interpretation.md)
reloaded 24 schedules and matched 165 location-night balances. The
gap denominator is verified cost. A finish day proof does not imply
an exact minute proof. The cost-minimizing witnesses need not be fastest.

## Separate earliest-day objective

The four-installation one-day minimum is 88. The six-installation
[one-day proof](../results/2026-12-18_110324_946902_5A_manifest/interpretation.md)
remains valid at 132. Allowing overnight factory stock of 0.21 m³
reduces that cost to 129.21. The eight-installation [one-day interval](../results/2026-12-18_112332_045942_5A_calendar/interpretation.md)
is 176–249. At ten, a [30-second search](../results/2026-12-18_113107_200331_dummy_scale_M5_P7_L2_makespan/interpretation.md)
returned UNKNOWN. A [constructed route plan](../results/2026-12-18_113300_913183_5A_10x1d_routes/interpretation.md)
passed replay at 10:23 for 314. The one-day floor is 216 from the
ten-installation stock proof. The remaining one-day cost gaps stay open.

The last-cut calendar excludes Day 1 for 12 and 14. The twelve-installation
cost witness and a [two-day fourteen-installation witness](../results/2026-12-18_113757_231785_5A_14x3d_grouped/interpretation.md)
establish the earliest day. The latter uses a three-day allowance and
finishes on Day 2 for 324.9227, with no subsequent operations. For 14,
actual [three-day](../results/2026-12-18_114050_266100_5A_14x3d_balance/interpretation.md)
and [four-day](../results/2026-12-18_114111_786075_5A_14x4d_balance/interpretation.md)
schedules carry positive stock across successive nights. The four-day
example costs 294.452599999. A four-day allowance also permits the
cheaper three-day schedule. The minimum cost of a finish on Day 4 or
later is at least 290. Seven full truck equivalents by volume do not
suffice because the installation order blocks unloading into the
limited site. At least eight site deliveries are necessary.

## Reproduction and limitations

Run the archived notebook from the repository root in MS_Thesis with
the saved installations and horizon values in a preceding cell. Use
the specific copy under each result for historical comparisons. The
reference runs in notebooks 27, 31 and 36 use the control path. Run
35 after the saved runs exist. Its audit scans the dated campaign.
Verification reconstructs operating costs and inventory independently
of the daily solver. The first replay prices a proposal, then a second
replay checks it. The bound arguments are separate. A daily OPTIMAL
status alone certifies only its daily objective. Candidate counts include
duplicate schedules from different settings.

| Notebook | Role |
|---|---|
| 26 | Direct manifests and daily projection |
| 27, 31, 36 | Small-instance overnight enumeration under checked single-line assumptions |
| 28 | Direct and warehouse routes, restricted to one day |
| 29 | Regular-time schedules using multiple nights |
| 30 | Split unfinished welding and assembly |
| 32 | Batch consecutive kits while retaining cutting settings |
| 33 | Advance welding and release site storage through earlier placements |
| 34 | Vary shipment day boundaries |
| 35 | Check archived schedules, stock, delivery and duration floors |

These notebooks are diagnostics. They assume the verification fleet,
productivities and resource structure. Their enumerations are unsuitable
for 432 installations. No change to the active formulation or solver.
The project is still at 5A. No cost tolerance has been adopted.
Prioritize the earliest-day cost gaps and the 12-installation production
and storage coupling before claiming readiness. Keep time and cost
milestones distinct. The user has authorized horizon changes without
further approval.
