## Question

Can whole batches meet installation with the same staff and cargo by
shifting welding and dispatch within the day? Try one deterministic
construction. Keep only verified savings. Failure gives no proof.

## Interpretation

One construction passed full independent replay. Day 1 trips moved
27 minutes together. The first site delivery is minute 792 from
Day 1 midnight. Completion remains minute 5203, day 4
at 14:43, 4723
minutes after opening. Staffing, cargo, assembly and midnight stock are unchanged.

One setup and 19 changes over 56 cuts require
370 minutes. With setup at least as long as a change,
another line cannot reduce total operating minutes. Minimum line activation
plus minimum minute price times this workload gives 16840000.000000 in workbook
currency. Actual cutting cost 16840000.000000 matches it (0% Day 1 cutting gap).
The project upper bound changes from 112841883.643756 to 111561883.643756.
No unrestricted project lower bound was computed here. No solver or hint.
See [summary](summary.json) for inputs, time and process memory.

## Decision

Keep the improvement.
The rule assumes all cuts on opening day and single-segment welds.
Use replay to reject bad proposals. No global project proof.
