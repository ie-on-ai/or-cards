# VERIFY - card 10, minimum spanning tree
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic layout graph, metres.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX Kruskal MST | 11 m, 5 links, connected | brute force | - |
| (b) rustworkx minimum_spanning_tree | 11 m | same | pass |
| (c) NetworkX Prim MST | 11 m | same | pass |
| (d) brute force over 126 five-edge subsets | 11 m | same | pass |
| Rust card10 min_spanning_tree | 11 m | same | pass |
Result: **PASS**. MST edges (1,2)=1,(1,3)=2,(3,4)=2,(0,2)=3,(4,5)=3 -> 11. n-1 links, connected, no cycle.
