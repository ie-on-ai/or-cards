# Card 4 verify: job-shop scheduling (OR-Tools CP-SAT 9.15.6755)
Numbers from `output.txt`.

| check | result |
|---|---|
| ft06 (Fisher & Thompson 6x6), CP-SAT, 8 workers | OPTIMAL makespan 55, bound 55, 0.01 s |
| Published value | 55: lower bound 55 and best known 55 in Weise's jsspInstancesAndResults table (https://github.com/thomasWeise/jsspInstancesAndResults, README row "ft06"). Instance data from OR-Library jobshop1.txt (http://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/jobshop1.txt, data I copied match). -> PASS |
| Independent feasibility check of the ft06 schedule (`check`: job order, no machine overlap) | passes, recomputed makespan 55 |
| Toy 4x3, no maintenance: CP-SAT / brute force over (4!)^3 = 13 824 order combinations | 12 / 12 -> PASS |
| Toy 4x3, machine 1 down [4,7): CP-SAT / brute force | 15 / 15 -> PASS (maintenance costs 3 hours of makespan) |

Brute force: each combination of machine orders is decoded into earliest-start times (an operation that would overlap the window waits until it ends); 1 860 of the 13 824 combos are deadlock-free. Takes 0.02 s.
Result: PASS. Limit: the toy is tiny; the brute force does not scale (it is only a check). The OR-Library page itself states no optimum; the value 55 comes from the Weise table (which lists it as both bound and best known).

## Current checks (LaTeX block, limits, 검증 section)
The model stays in CP-SAT (intervals and no-overlap; a big-M MILP would lose what the card teaches), and the notebook gains
the formulation as a LaTeX block. Limits: `max_time_in_seconds` 60 and `max_memory_in_mb` 4000; a status other than OPTIMAL
prints `ERROR ...` and exits 1. All times are integers, so the run ends with 13 lines `PASS <check> (exact, integer
times)` (`FAIL` and exit 1 otherwise, checked once by setting the published value to 54 in a copy): for ft06 the bound
equals the makespan, the makespan equals the published 55, the schedule keeps job order and no-overlap for every operation,
and the recomputed makespan equals the solver's; for each toy case (no maintenance, machine 1 down [4,7)) the bound equals
the makespan, the makespan equals the brute force over (4!)^3, the schedule is feasible including the maintenance window,
and the recomputed makespan equals the solver's; finally the maintenance delay is 15 - 12 = 3 hours.
