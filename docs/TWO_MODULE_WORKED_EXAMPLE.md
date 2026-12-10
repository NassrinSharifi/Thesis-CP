# What can the manager buy with two extra assembly workers?

This hand calculation isolates S1-M1 and S2-M1 from the 432-module case.
Both are medium M0 modules at level 11. Each uses one plate of each type
P-0, P-108, P-1 and P-225. Removing all other modules removes their
prerequisites and resource demand. Sequential slice order still applies.
The example uses the synthetic case-study tariffs, shifts and durations
in the [normalized input](../results/2026-12-08_234519_874667_Structure-Data-v1_cost/inputs/normalized.json).
Times are minutes after midnight on day zero. Both alternatives use the
same upstream schedule to isolate the effect of staffing.

| Operation | Minutes | Resource and calculation |
|---|---|---|
| Cut eight plates | 480–546 | One line. Cut two copies of each type together. Initial setup 12, three changes of 10, eight cuts of 3. |
| Weld slice 1 module | 546–618 | One welder consumes a complete four-plate kit and works 72 minutes. |
| Weld slice 2 module | 618–690 | The same welder consumes the second kit. |
| Deliver both modules | 690–741 | One direct trip. Load 8, drive 35, unload 8. The truck returns empty by 781. |

For example, the first P-0 finishes at minute 495 and its identical copy at
498. Either copy can satisfy either kit. Both completed modules together
occupy 1,954,827,780 volume units, below factory, truck and site capacities
of 10, 20 and 20 billion units respectively. Neither module is stored overnight.

| Site decision | Slice 1 assembly | Slice 2 assembly | Crane C1 reservations | Finish |
|---|---|---|---|---|
| One core worker | 741–858 | 858–975 | 741–747 and 858–864 | 16:15 |
| One core plus two temporary workers | 741–780 | 780–819 | 741–747 and 780–786 | 13:39 |

Each module requires 117 person-minutes. Three workers take 39 minutes.
The two modules compete for the same crew and crane, but slice precedence
already serializes them here. Hiring a second crane alone saves zero time.
The one-worker schedule uses 15 minutes of permitted assembly overtime
after 16:00. The faster schedule stays within regular hours.

| Day-zero charge in Toman | One worker on assembly | Three workers on assembly |
|---|---:|---:|
| Cutting line, daily plus 66 operating minutes | 7,112,000 | 7,112,000 |
| Core welder, hire and day pay | 2,600,000 | 2,600,000 |
| One direct trip | 2,600,000 | 2,600,000 |
| Crane contract, day charge and 12 operating minutes | 62,420,000 | 62,420,000 |
| Core assembly worker, hire and day pay | 2,100,000 | 2,100,000 |
| Temporary assembly workers | 0 | 4,100,000 |
| Assembly overtime | 75,000 | 0 |
| **Total** | **76,907,000** | **80,932,000** |

With these upstream decisions fixed, the faster schedule buys 156 minutes
for 4,025,000 Toman. It meets a 14:00 deadline. A full regular shift earlier
than 16:15 would mean 08:15, before these kits are even welded. These two
hand-checked alternatives establish a staffing effect. Finding the cheapest
schedule for a deadline requires reopening the upstream decisions as well.

## Revised assembly workload and solver replay

Assembly now reserves the whole crew through the first minute that covers
the estimated workload. For 117 person-minutes and two workers this gives
59 minutes per module. S1-M1 runs from 741 to 800 and S2-M1 from 800 to
859. One temporary worker costs 2,050,000 Toman and avoids 75,000 Toman
of overtime. Total cost is 78,882,000 Toman and completion is 14:19.

CP-SAT minimized completion for each fixed staffing and upstream scenario
on the two-module instance. All three attained the calculated finishes
(975, 859 and 819) and costs, and passed independent schedule replay.

## Decisions the revision should preserve

- Choose cutting sequence and release complete kits. Copies of the same
  plate type can be counted together when their availability is preserved.
- Choose staffing and overtime within actual crew limits. Define how
  effort, crew changes and rounding work before selecting the time unit.
- Choose shipment timing, consolidation and eligible routes while enforcing
  inventory, truck availability through return and handling shifts.
- Preserve installation precedence and reserve the crane for placement.
  Reconstruct each installation from any proposed aggregate representation.
