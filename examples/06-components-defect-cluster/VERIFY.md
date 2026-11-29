# VERIFY - card 6, defect clustering (connected components)
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic 6x6 map.
Failing dies: scratch [0,1,7,8,14,15] (orthogonal-adjacent chain) + isolated [35,24,5].
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX connected components | 4 clusters, sizes [6,1,1,1] | hand | - |
| (b) rustworkx connected_components (failing dies only) | [6,1,1,1] | same | pass |
| (c) hand union-find | [6,1,1,1] | same | pass |
| Rust card06 connected_components | 4 clusters | same | pass |
Result: **PASS**. One scratch of 6 + 3 single fails. rustworkx graph must contain only failing dies, else
non-failing dies appear as extra singleton components (fixed during the check).
