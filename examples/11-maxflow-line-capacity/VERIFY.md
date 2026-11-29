# VERIFY - card 11, max-flow / min-cut
Versions: Python 3.12.12, NetworkX 3.7; Rust petgraph 0.8.3. Synthetic capacitated network, wafers/hr.
caps: 0->1:10,0->2:5,1->2:3,1->3:8,2->3:7,3->4:12.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX maximum_flow 0->4 | 12 wafers/hr | min-cut | - |
| (b) minimum_cut value (max-flow min-cut theorem) | 12; cut link 3->4 | equal to flow | pass |
| (c) hand augmenting paths 0-1-3-4 (8) + 0-2-3-4 (4) | 12 | same | pass |
| Rust card11 ford_fulkerson | 12 | same | pass |
Result: **PASS**. Bottleneck is the 3->4 link (12). rustworkx 0.18.1 has no s-t max-flow, so NetworkX is the
tool here; the hand sum is a valid augmenting-path accounting (NetworkX's own decomposition differs but totals 12).
