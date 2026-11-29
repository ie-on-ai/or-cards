# VERIFY - card 9, strongly connected components
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic re-entrant flow.
edges: 0->1,1->2,2->1,2->3,3->4,4->5,5->3,5->6 (loops 1<->2 and 3<->4<->5).
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX strongly_connected_components | [[0],[1,2],[3,4,5],[6]] | hand | - |
| (b) rustworkx strongly_connected_components | same | same | pass |
| (c) hand Kosaraju (finish order + transpose DFS) | same | same | pass |
| Rust card09 kosaraju_scc | same | same | pass |
Result: **PASS**. 4 SCCs: two re-entrant loops plus the one-way start and end.
