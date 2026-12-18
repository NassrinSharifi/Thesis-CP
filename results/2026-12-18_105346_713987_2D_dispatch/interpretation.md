## Question

Can whole batches meet installation with the same staff and cargo by
shifting welding and dispatch within the day? Try one deterministic
construction. Keep only verified savings. Failure gives no proof.

## Interpretation

One construction passed full independent replay. Day 1 trips moved
0 minutes together. The first site delivery is minute 548 from
Day 1 midnight. Completion remains minute 596, day 1
at 09:56, 116
minutes after opening. Staffing, cargo, assembly and midnight stock are unchanged.

One setup and 3 changes over 16 cuts require
37 minutes. With setup at least as long as a change,
another line cannot reduce total operating minutes. Minimum line activation
plus minimum minute price times this workload gives 39.000000000 in workbook
currency. Actual cutting cost 39.000000000 matches it (0% Day 1 cutting gap).
The project upper bound changes from 88.000000000 to 88.000000000.
No unrestricted project lower bound was computed here. No solver or hint.
See [summary](summary.json) for inputs, time and process memory.

## Decision

Retain the control.
The rule assumes all cuts on opening day and single-segment welds.
Use replay to reject bad proposals. No global project proof.
