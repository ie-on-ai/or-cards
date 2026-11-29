# VERIFY - card 12, bipartite maximum matching
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic jobs 0..3, machines 4..7.
edges: (0,4),(0,5),(1,4),(2,5),(2,6),(3,6),(3,7).
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX bipartite.maximum_matching | 4 jobs [(0,5),(1,4),(2,6),(3,7)] | brute force | - |
| (b) rustworkx max_weight_matching(max_cardinality) | 4 | same | pass |
| (c) brute force largest endpoint-disjoint edge set | 4 | same | pass |
| (d) naive first-come greedy | 3 jobs {0:4,2:5,3:6} | shows greedy gap | pass |
| Rust card12 maximum_matching | 4 | same | pass |
Result: **PASS**. A perfect matching of 4 exists; first-come greedy blocks job1 and places only 3.
Teaching source: Stanford CS261 Lecture 14 (bipartite matching and vertex cover); NetworkX tutorial secondary.
