# Experiment 2A.0

## Question

Does the cutting subproblem reproduce the original three-line schedule?

## Interpretation

Replay passed with 3 lines, 414 operating minutes and cutting cost 28248000.000000 Toman. Project cost was 122969883.643756 Toman. Finish stayed at Day 4, 14:43 (minute 5,203 from midnight, 4,723 minutes after opening). All downstream records and midnight stock matched.

The original cuts were fixed exactly, including line, type, sequence and
timing. The control reproduced 22, 11 and 23 cuts on L1, L2 and L3,
respectively. There were 21 changes and three initial setups. The 414
minutes are summed across lines. Activation cost 15,000,000 Toman and
operation cost 13,248,000. The 0.048 s feasibility result certifies
reproduction only. Before trying two lines the line-count interval was
[2, 3], a 33.33% gap relative to three. The [deadline check](deadlines.json)
shows why one line is impossible by 10:16.

A conservative factory check moved all plate arrivals to opening and
retained original weld and load events. Even this envelope peaked at
3.718462 m³ against 5 m³ capacity. Independent [replay](verification.json)
checked actual event times. All cuts stay on Day 1. With fixed consumption,
midnight balances and all other charges are consequently preserved.

[Summary](summary.json) and [cut records](tables/cuts.csv) use the archived
14-installation inputs. One worker, seed 0, 10 seconds allowed. The summary's
`changes` field records changeovers. It overwrote the working-tree
listing in this run. The Git revision and executed notebook were retained.

## Decision

Accept the control and test two lines without a hint. The original costs are a baseline, not a proof of minimum cost.
