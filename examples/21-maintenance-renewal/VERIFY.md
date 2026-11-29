# Verify card 21: maintenance and renewal (numpy 2.5.4, Python 3.12.12). Wall time 10.3 s.
Data: assumed textbook-style transition matrix and costs (failure replacement 100, planned 20). Synthetic: invented
here, not taken from the cited sources (provenance/2026-11-28-cards-1-2-10.md).

## Expected time to failure: PASS
Linear system (I-Q)t = 1 gives 9.8214 weeks from state 1 (states 2..4: 6.4286, 4.6429, 2.5).
Hand check of the last states: t4 = 1/0.4 = 2.5; t3 = (1 + 0.25*2.5)/0.35 = 4.6429. Both match.
Simulation of 200000 lives: 9.8300 +- 0.0283 (mean, 95%). The gap 0.009 is inside the interval.

## Policy comparison by cost per week: PASS
Renewal-reward formula vs 10 independent simulations of 100000 weeks (mean +- 95% t-interval):
| policy | formula | simulation |
|---|---|---|
| run to failure | 10.1818 | 10.1804 +- 0.0336 |
| replace at age 8 weeks (best of 1..40) | 9.1695 | 9.1807 +- 0.0629 |
Other intervals by formula: 4 weeks 10.2735, 12 weeks 9.4775. Best fixed interval beats run-to-failure by 9.9% under these assumed costs.
Limits: only two intervals were simulated; the others rest on the formula. Replacement is instant; downtime is inside the failure cost. The policy is age-based and ignores the observed condition state (a condition-based rule would do better; not built).
