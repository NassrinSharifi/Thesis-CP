# Experiment 1C.3

## Question

How tight is the unrestricted daily makespan bound?

## Interpretation

Minute 542 from midnight (Day 1, 09:02) is 62 minutes from opening. Replay confirms the exact minute optimum of 553 (09:13, 73 minutes from opening). The relaxation leaves 11 minutes, or 15.07% of the verified duration. The day gap is zero. Both finishes are on Day 1.

The daily solver proved its own optimum with zero gap, one worker and no fixed decisions or hints. Only the minute reference was replayed. The daily plan itself need not be executable.

## Decision

Retain 542 as the current reference for these inputs. It matches the
initial floor, so daily search gave no extra minute improvement. The
historical 541 belongs to an earlier run. The 11-minute difference alone
does not identify a single cause. General validity requires further checks.
