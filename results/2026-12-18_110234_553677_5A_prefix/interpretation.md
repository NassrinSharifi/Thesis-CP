## Question

Does linking kit prefixes, truck manifests and assembly order close
the one-day cost gap? Compare with the unrestricted full CP run.

## Interpretation

Control replay passed. Its upper bound is 140.000000000.
The original lower bound is 113.000000000. Enumerating nondominated prefixes
and ordered manifest shapes gives a direct single-worker-per-pool bound
of 132.000000000 capped at the incumbent. Other branches cost at
least 130.000000000. Overall bounds 130.000000000 to 140.000000000, cost gap 7.14%.
A relaxed sequence is not yet an executable schedule. One deterministic
pass. See [inputs, timing and memory](summary.json).

## Decision

Try full replay of a matching schedule before claiming closure.
