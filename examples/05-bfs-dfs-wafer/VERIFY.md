# VERIFY - card 5, BFS/DFS on a wafer grid
Versions: Python 3.12.12, NetworkX 3.7, NumPy 2.5.5; Rust petgraph 0.8.3 (rustc 1.100.0). Synthetic 4x4 die grid.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX BFS die 0->15 | 6 hops | brute force | - |
| (a) brute force over all simple paths 0->15 | 6 hops | same | pass |
| (b) DFS preorder from die 0 | 16/16 dies | all reached | pass |
| (c) adjacency list == adjacency matrix, every die | True | same neighbours | pass |
| Rust card05 (unit-weight Dijkstra + Dfs) | 6 hops; 16 dies | same | pass |
Result: **PASS**. 6 = 3 right + 3 down on a 4x4 grid. Brute force scales only to tiny maps (the card's point).
