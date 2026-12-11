# VERIFY - card 1, product mix (LP)
Versions: Python 3.12.12, SciPy 1.18.1, highspy 1.16.0 (HiGHS 1.16.0), PuLP 4.2.0, NumPy 2.5.4. Synthetic numbers.
Run: `run.sh`. Whole script wall time 0.42 s (including imports); HiGHS solve 1.0 ms (SciPy), 0.5 ms (PuLP).

Model: max 40A+30B+50C; group 1: 2A+B+3C<=100; group 2: A+2B+2C<=80; group 3: 3A+B+C<=90.

| Check | Result | Expected | Pass |
|---|---|---|---|
| SciPy HiGHS plan A,B,C / profit | 20, 15, 15 / 2000 | - | - |
| PuLP + HiGHS plan / profit | 20, 15, 15 / 2000 | same as SciPy | pass |
| Hand method: all 3 groups full, solve 3x3 `hours @ x = cap` | 20, 15, 15 | same | pass |
| Shadow prices (SciPy marginals) | 10, 8, 4 | - | - |
| Perturb capacity +1 h on group 1/2/3, re-solve: profit gain | 10, 8, 4 | = shadow prices | pass |
| Solve the dual LP (min cap.y, A^T y >= profit): y, objective | 10, 8, 4; 2000 | strong duality: objective = 2000 | pass |
| PuLP constraint `.pi` | 10, 8, 3.9999999999999996 | 10, 8, 4 | pass (float noise) |

Result: **PASS**. The plan is non-degenerate (3 constraints tight, 3 products positive), so the duals are unique and a +1 step
stays in the same basis; for a larger step the gain would change (the shadow price is valid only over a range).
Sign: SciPy returns marginals of the minimised (negated) problem, so the script flips the sign.
Not checked: the validity range of each shadow price (SciPy's HiGHS interface does not give ranging).

## Two products on a plane (`plane.py`, added 2026-12-03)
Same three groups, product C dropped: max 40A+30B; 2A+B<=100; A+2B<=80; 3A+B<=90. Run by `run.sh` after `model.py`.

| Check | Result | Expected | Pass |
|---|---|---|---|
| HiGHS dual simplex plan A,B / profit | 20, 30 / 1700 | - | - |
| HiGHS interior point plan / profit | 20, 30 / 1700 | same as simplex | pass |
| Every corner listed (pairs of boundary lines that meet inside all limits) | (0,0) 0; (30,0) 1200; (20,30) 1700; (0,40) 1200 | best corner = HiGHS plan | pass |
| Hand-written tableau simplex, Dantzig's rule (largest profit per unit enters) | (0,0) -> (30,0) -> (20,30), 2 steps | ends at HiGHS plan, every stop a listed corner | pass |
| Hours used at the plan | 70 / 80 / 90 of 100 / 80 / 90 | group 1 has 30 h spare | - |
| Shadow prices; +1 h re-solve gain | 0, 10, 10; 0, 10, 10 | equal | pass |
| +1 h plans (fractional units allowed) | group 2: 19.8, 30.6; group 3: 20.4, 29.8 | - | - |
| Whole units, every pair tried, +0..+5 h on group 2 | 1700, 1700, 1700, 1720, 1720, 1750 | never above the fractional profit 1700..1750 (+10 per hour); equal at +0 and +5 | pass |

Independent methods: the corner list and the whole-unit search use no solver; the tableau walk is written here and shares
no code with HiGHS. Not checked: other pivot rules (only Dantzig's), and plans with more than two products on a plane.
