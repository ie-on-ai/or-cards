# VERIFY - card 16, shortest paths as DP (Bellman-Ford)
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic net-cost graph.
edges: S->A 1, S->B 2, B->A -3 (recovery credit), A->C 4, B->C 3, C->D 2, A->D 6.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) hand DP d[k][D], k=0..4 | [inf,inf,7,5,5]; cheapest 5 | recurrence | - |
| (b) NetworkX bellman_ford S->D | 5, path S-B-A-D | brute force | pass |
| (b) rustworkx digraph_bellman_ford_shortest_path_lengths | 5 | same | pass |
| (c) brute force cheapest simple path | 5, S-B-A-C-D | same | pass |
| (d) Dijkstra on the negative credit | raises ValueError | not applicable | pass |
| (e) add A->B=1 (cycle -2): bellman_ford | NetworkXUnbounded | negative cycle flagged | pass |
| Rust card16 bellman_ford | S->D = 5; negative cycle detected true | same | pass |
Result: **PASS**. Two cheapest paths tie at 5 (S-B-A-D and S-B-A-C-D). DP table converges by k=3.
Teaching source: MIT 6.006 OCW Fall 2011 L17 (Bellman-Ford), L19 (DP I: shortest paths).
Note: petgraph bellman_ford needs float weights and returns a Paths struct (distances/predecessors).
