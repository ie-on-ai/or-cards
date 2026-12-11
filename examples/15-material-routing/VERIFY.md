# Verify card 15: routing, 1 depot, 2 vehicles with capacity (OR-Tools 9.15.6755, Python 3.12.12)

Synthetic instances (seed 7, integer coordinates 0-100, depot at 50,50, demands 1-5, rounded Euclidean distance).
Capacity = 60 % of total demand, so it binds (8 stops: demand 23, cap 14; 12 stops: demand 34, cap 21).
Independent methods: (a) brute force over all 8! = 40,320 orders x 9 cut points (0.2 s); (b) exact Held-Karp
dynamic programme over stop subsets, then best split into two feasible subsets (0.0 s even at 12 stops).

| instance | OR-Tools PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH | OR-Tools SAVINGS + TABU_SEARCH | brute force | exact DP |
|---|---|---|---|---|
| 8 stops | 324 (5.0 s limit) | 324 (5.0 s) | 324 | 324 |
| 12 stops | 331 (5.0 s) | 331 (0.1 s) | not run (12! too big) | 331 |

Result: PASS. Both strategies match the exact optimum on both instances; the two 12-stop routes differ in order
but are mirror images of each other (same length). The route sets differ between strategies only in direction.
Exact or heuristic? HEURISTIC. OR-Tools routing gives no optimality proof; its docs say it "sometimes returns
solutions" that are not optimal (https://developers.google.com/optimization/routing, checked 2026-12-11). Agreement
here is evidence for small instances, not a guarantee. These instances are easy: the DP solves them instantly, so
for 12 stops OR-Tools is not needed; it matters when stops number in the hundreds.
Caveat: SAVINGS + TABU_SEARCH finishing in 0.1 s on 12 stops despite a 5 s limit was not investigated.
GLS always uses its full time limit (5 s), so its wall time says nothing about difficulty.
