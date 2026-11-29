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
