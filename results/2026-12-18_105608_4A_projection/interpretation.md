# 4A · Projection audit

## Question

Does every full feasible schedule admit a daily solution of equal finish
and no higher cost? Review src/daily.py (default build_daily without
optional checkpoints) against src/model.py, src/inventory.py and
src/schedule.py. This is a logical review, with no new numerical solve.

## Interpretation

For the daytime calendars in the campaign, assume positive work and
journey durations, nonnegative rates, identical rules within each cohort,
valid shared work windows and workload floors, and positive storage at
factory and site. Take any minute solution completing by the tested limit.

1. Use actual first and last assembly times of each group on the compressed
   work calendar. This preserves precedence and maximum completion. A
   group's daily occupied person-minutes cannot exceed the intersection
   of its span and that shift times maximum staff. The span meets each
   necessary group bound provided those shared bounds hold.
2. Count actual starts and finishes by cohort. Credit actual person-minutes,
   subtracting final assembly rounding only from the last segment. The
   subtraction is strictly less than its crew, so the segment still earns
   at least one unit. Each unfinished job still needs at least one. First
   segments cover placement, including single-segment jobs because
   placement does not exceed effort. Sum the per-job crew limits over
   jobs begun by today and unfinished yesterday. Count actual crane uses,
   contracts and placement minutes. Staff and equipment overtime can use
   actual overtime, since work above regular capacity is unavoidable.
   New final-day welds must all fit before the last factory load. The
   shortest enabled load gives an optimistic cutoff.
3. Count each cut by completion day, each line activation and first use.
   Each distinct type beyond one per active line needs a change. Every
   newly introduced type needs either a first setup or a change. Choose
   the maximum of those two nonnegative change requirements and zero.
   It fits the type count domain and is at most actual changes. Assign
   actual line minutes, including repeat changes. Thus aggregate work
   fits and actual cutting charges are representable.
4. Group trips by route and loading and arrival days. Each actual start
   lies in its arc. The spacing bound per truck follows from round-trip
   length. Minimum overlap with a day occurs at an endpoint of the
   enclosing start interval, so summed minimum overlap cannot exceed
   fleet availability. Factory modules occupy space before loading and
   site modules after arrival. Manifest volume and large-item inequalities
   follow per trip, including direct trips. No warehouse staging bound
   is needed for immediate transfers.
5. Sum simultaneous events through each midnight. Cut plates leave at
   weld start. Factory WIP becomes completed stock at weld end. Site WIP
   remains until assembly ends. Cargo in transit is outside these stocks.
   Induction from empty initial balances gives identical nightly volume,
   holding cost and empty final balances.
6. With actual overtime and activations retained the objective can equal
   the minute cost, satisfying its shared floor. Minimizing auxiliary
   charges can only lower the projected cost. Hence the daily optimum
   bounds the minute optimum from below under the stated hypotheses.

## Decision

Use the default relaxation conditionally. This argument is parametric
and covers the aggregation step. It does not independently certify the
shared window generators, optional checkpoints, arbitrary midnight
calendars or a reverse reconstruction. Recheck any changed assumptions.
The earlier 1C numerical checks test implementation agreement separately.
