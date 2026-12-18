# Experiment 2A.1

## Question

Can two lines supply all the original welding starts on time?

## Interpretation

Replay passed with 2 lines, 492 operating minutes and cutting cost 25744000.000000 Toman. Project cost was 120465883.643756 Toman. Finish stayed at Day 4, 14:43 (minute 5,203 from midnight, 4,723 minutes after opening). All downstream records and midnight stock matched.

The solver found a schedule **without a hint** in 1.989 seconds. L1
cut 14 plates and L2 cut 42. The [deadline certificate](deadlines.json)
shows why a single line cannot work. By Day 1 at 10:16, modules S1-M2,
S1-M3 and S1-M9 need 12 plates across 11 types. Even allowing perfect
batching, 36 minutes of cuts, 12 minutes of setup and 100 minutes of
changes exceed the 136 available minutes by 12. Thus at least two lines
are necessary. The [verified solution](verification.json) supplies the
upper bound of two, closing the line-count gap to zero.

The solver's OPTIMAL label concerns feasibility. Cutting cost was free
to vary. Thirty changeovers raised operating time by 78 minutes versus
the control. The 5,000,000 Toman reduction in activation charges was
partly offset by 2,496,000 extra operating cost. Net saving was 2,504,000
Toman. The restricted cutting cost was still 3,840,000 above its floor.

[Summary](summary.json) and [cut records](tables/cuts.csv) use the archived
14-installation inputs. One worker, seed 0, 30 seconds allowed. The summary's
`changes` field records changeovers. It overwrote the working-tree
listing in this run. The Git revision and executed notebook were retained.

## Decision

Retain two as the minimum with these weld starts. Optimize cutting cost next because feasibility alone left 30 changes.
