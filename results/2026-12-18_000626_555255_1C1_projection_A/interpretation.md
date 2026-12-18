# Experiment 1C.1

## Question

Can the daily model represent Schedule A at 09:13 for at most 163 units?

## Interpretation

**Pass.** [Replay](replay.json) confirmed the original schedule at 163
synthetic units, finishing on Day 1 at 09:13 (minute 553 from midnight,
73 minutes after opening). All three workbook hashes matched. All
[47 daily decisions](projection.json) agreed with the independent reference
and were fixed by equality, including two zero cargo counts. No nonzero
decision was missing. All four assembly windows, the same-day warehouse
transfer, staffing, trips, crane placements and finish were preserved.
All closing stocks and unfinished work were zero in both representations.

Both bounds were **158** for the fixed projection only. The solver's 0%
gap concerns the minimum relaxed charge with these 47 decisions fixed.
The 5-unit difference from replay measures an omitted sequencing cost.
It is neither a global bound nor a saving achieved by an executable schedule.

| Synthetic units | Replay | Daily projection |
|---|---:|---:|
| Cutting | 44 | 39 |
| Labour | 64 | 64 |
| Transport | 44 | 44 |
| Crane | 11 | 11 |
| Holding | 0 | 0 |
| Total | 163 | 158 |

**Why three changes cannot supply the first assembly.** Each module needs
one of each of four plate types. The single line must cut four of each.
With just three changes, it must finish the first three types completely
before cutting the first plate of the fourth type. The first kit therefore
needs 13 cuts at two minutes each, two minutes of setup and three one-minute
changes. Even starting at 08:00, the earliest complete kit is at 08:31.
With six minutes of welding and 13 minutes for the fastest delivery, the
first assembly could start no earlier than 08:50. The fixed start is 08:38.

The [actual sequence](../2026-12-17_223047_090461_dummy_scale_M2_P4_L2_makespan/tables/cuts.csv)
provides a kit at 08:19. It uses eight changes over the day, giving
42 operating minutes. The daily model prices just 37 minutes plus the
same two-unit line charge. This explains the entire observed difference.
The argument rules out three changes for these windows. Whether all eight
are necessary remains open.

[Settings and measurements](summary.json) record one worker, seed 0,
30 seconds allowed, zero tolerances and no optional checkpoints. The
final-day welding bound was retained. Build took 6.82 ms and solve took
4.31 ms. Peak process working set was 114.5 MiB. Available RAM was
1.78 GiB before and 1.79 GiB after the solve.

## Decision

Keep this example as a regression check. Preserve the current formulation.
Check Schedule B next. For overnight verification select a larger synthetic
schedule with measured nonzero stock at midnight. A multi-day duration
alone does not establish carryover. General validity remains open.
