# Case-study parameter review

These are working copies of the benchmark inputs. The original workbooks
reproduce the published runs. Edit [production and assembly](production_assembly.xlsx)
and [transport and storage](transport_storage.xlsx) here. The revised
workbooks load and were used in the December 11 case-study checks. See the
[project status](../../../docs/PROJECT_STATUS.md) for the tested scope.

| Operating decision | Agreed setting |
|---|---|
| Factory welding | Up to 4 core and 2 temporary workers, with up to 2 on a module |
| Site assembly | Up to 5 core and 2 temporary workers, with up to 3 on a module |
| Working time | 08:00–16:00 regular shift, with factory and site overtime through 17:00 |
| Equipment | Three cutting lines and one available crane |
| Dedicated trucks | 2 factory-to-warehouse, 2 warehouse-to-site, 1 factory-to-site |
| Warehouse role | Optional routing. Warehouse holding must be cheaper than both factory and site holding. |

Edit welding person-minutes on `Volume bands` and assembly person-minutes
and crane minutes on `Assembly`. Each original installation level has
one row per volume band. Crane placement remains part of assembly effort.

Current holding rates are 6,000 Toman/m³/night at the warehouse, 30,000 at
the factory and 18,000 at the site. Current route prices are 1,100,000
Toman for a factory-to-warehouse trip, 1,050,000 for warehouse-to-site and
3,500,000 for direct delivery. The two-leg sum compares one trip per leg
with one direct trip. Shipment consolidation can change the charge per
module. Review routing, storage capacities and tariffs together and use
an explicit comparison with direct-only routing once the scenario is ready.

## Proposed workload tables for review

The structure is about three storeys high. The twelve installation levels
(0–11) are construction sequence bands. Grouping adjacent levels into
six pairs changes the workload lookup. Each original level still has its
own position in the installation sequence. The structure workbook supplies
installation order and module volume, with no elevations or observed
operation times.

| Volume band | Modelled volume (m³) | Modules | Welding (person-minutes) |
|---|---:|---:|---:|
| Small | 0–<0.20 | 64 | 45 |
| Medium | 0.20–<0.55 | 128 | 60 |
| Large | 0.55–0.80 inclusive | 108 | 80 |
| Extra-large | >0.80–<1.20 | 132 | 105 |

Welding occurs at the factory. Volume is a proxy for handling and fit-up
effort, pending information about the welds. Site assembly increases by
10 person-minutes between successive level groups within a volume band.
This models greater effort for access, alignment and fastening higher up.
Small modules allow up to two assemblers on a module. The other bands allow
up to three.

| Installation levels | Small | Medium | Large | Extra-large |
|---|---:|---:|---:|---:|
| 0–1 | 60 | 80 | 105 | 130 |
| 2–3 | 70 | 90 | 115 | 140 |
| 4–5 | 80 | 100 | 125 | 150 |
| 6–7 | 90 | 110 | 135 | 160 |
| 8–9 | 100 | 120 | 145 | 170 |
| 10–11 | 110 | 130 | 155 | 180 |

Assembly values are total person-minutes per module and include the crew's
work during placement. The table below gives crane occupancy in elapsed
minutes. Levels 0–3 are crane-free except for modules over 0.80 m³ at levels
2 and 3. The first representable volume over 0.80 m³ in the workbook is
0.8000000005 m³, based on the 0.5 mm³ volume quantum. The proposed times
rise more sharply where crane work starts, then approach 30 minutes.

| Installation level | Small | Medium | Large | Extra-large |
|---|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 0 | 0 |
| 2 | 0 | 0 | 0 | 12 |
| 3 | 0 | 0 | 0 | 18 |
| 4 | 8 | 12 | 16 | 23 |
| 5 | 11 | 15 | 19 | 26 |
| 6 | 13 | 17 | 21 | 28 |
| 7 | 14 | 18 | 22 | 29 |
| 8 | 15 | 19 | 23 | 30 |
| 9 | 16 | 20 | 24 | 30 |
| 10 | 17 | 21 | 25 | 30 |
| 11 | 18 | 22 | 26 | 30 |

The revised values imply 33,060 welding and 53,380 assembly person-minutes
for this structure. The assembly workload alone requires at least 15 days
at the maximum of seven assemblers and 540 minutes per assembler per day.
The crane table assigns 320 lifts and 6,460 crane-minutes, requiring at
least 12 days of crane availability. These are separate workload lower
bounds. Module availability, crane conflicts and precedence can increase
the finish day.

## Checklist before solving

| Input group | Where to inspect it | Current setting or decision to confirm |
|---|---|---|
| Structure and sequence | Original structure workbook and run policy | 432 modules in two repeated slices. Review sequential versus parallel slices. Confirm two-level workload bands and retention of original level precedence. |
| Calendar and units | `Project`, `Labour`, `Cutting`, `Cranes` | All calendar days are working days. Agreed 08:00–16:00 plus one hour of overtime. The workbook plans over 40 days. Review the nominal start date and 7.5 mm plate thickness. Currency and volume quanta are numerical precision settings. |
| Workforce and tasks | `Labour`, `Volume bands`, `Assembly` | Headcount and useful crew limits are agreed. Confirm proposed volume cutoffs and welding and assembly work estimates, crew productivity, and overnight pause/support assumptions. |
| Labour tariffs | `Labour` | Welding hire/core day/temp day/overtime per person-minute are 750,000 / 1,850,000 / 2,550,000 / 6,000 Toman. Assembly rates are 650,000 / 1,450,000 / 2,050,000 / 5,000. Confirm billing basis and rates. |
| Fabrication equipment | `Cutting`, `Lines` | Three lines at 3 minutes per plate. Initial setup is 35 minutes and changeover is 15 minutes. Each line costs 5 million Toman per active day, 32,000 per operating minute and 40,000 per overtime minute. |
| Lifting | `Cranes`, `Assembly` | One crane and the agreed lower-level lift exception. Review the proposed placement minutes, 1.25 m³ modelled lift eligibility, and contract/active day/operation/overtime rates of 50 million / 12 million / 35,000 / 50,000 Toman. Volume is a model proxy for crane eligibility. |
| Transport | `Routes`, `Truck` | Agreed fleet and 3.5 million Toman direct rate. The entry is 10 m³ per truck and 8 minutes each for loading and unloading. Loaded drive/empty return times are 45/18 (FW), 60/22 (WS), and 85/40 (FS) minutes. Confirm whether these faster returns are intended. |
| Storage and warehouse routing | `Storage` and handling assumptions | Review capacities of 5 / 20 / 10 m³ at factory/warehouse/site, the existing holding rates, and the 24-hour warehouse rule. Compare route use and cost with direct-only service. |
| Run objectives | Run settings | Confirm the completion-day and cost comparison scenarios and any deadline after the operating inputs are approved. |
