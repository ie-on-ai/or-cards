# VERIFY - card 0 (prologue), P vs NP
Versions: Python 3.12.12, NetworkX 3.7, NumPy 2.5.5; Rust petgraph 0.8.3 (rustc 1.100.0). Synthetic graphs.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (P) Dijkstra 0->7 on a fixed 8-node graph | 29 | brute force | - |
| (P) brute force over all simple paths 0->7 (110 paths) | 29 | same | pass |
| (P) Dijkstra wall time, n=50/100/200/400 | 0.52/0.25/0.50/2.83 ms | stays polynomial | demonstration |
| (NP) TSP brute force n=6..10, tours=(n-1)! | 120/720/5040/40320/362880 | factorial | pass |
| (NP) TSP wall time n=6..10 | 0.05/0.27/1.95/15.80/135.80 ms (~5.7-8.6x per step) | factorial growth | demonstration |
| (NP) n=10 optimum: brute force vs Held-Karp DP | 269 vs 269 | same | pass |
| Rust card00: Dijkstra S->D | 20 | card 8 | pass |
| Rust card00: TSP n=6 tours / optimum | 120 / 28 | Python brute force 28 | pass |
Result: **PASS**. The contrast is the point: shortest path (P) stays in ms at n=400; TSP (NP-hard) brute force
is ~minutes by n=13 (12! ~ 479M tours at the measured ~0.37 µs per tour, about 3 min; an estimate, not run).
Notes: wall times are machine-dependent (M5 Max); the claim is the growth *class*, not absolute ms. P vs NP is
still open. OpenAI's ETH refutation (2026-10-26, official) gives a subexponential k-SAT algorithm, NOT a fast TSP
algorithm — TSP's best exact algorithms still take ~2^n (Fortnow, Computational Complexity blog, 2026-10-28,
independent). Cite the scope caveat whenever the ETH result is used.

2026-11-30 correction: the check graph's 18 edge weights are now drawn from one generator (seed 7). Before, a fresh generator per edge gave every edge the weight 47, so the comparison was degenerate; now the weights take 17 distinct values and the shortest distance, 29 (the direct edge 0-7), equals the minimum over all 110 simple paths.
