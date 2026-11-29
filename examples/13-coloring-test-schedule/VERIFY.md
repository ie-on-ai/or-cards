# VERIFY - card 13, graph coloring
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic conflict graph, 5 nodes.
edges: (0,1),(1,2),(2,0),(2,3),(3,4),(4,0) (a triangle forces 3 colors).
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX greedy_color DSATUR | 3 slots, proper | chromatic number | - |
| (b) rustworkx graph_greedy_color(Saturation) | 3 slots, proper | same | pass |
| (c) brute-force chromatic number (k=1,2,3) | 3 | same | pass |
| Rust card13 dsatur_coloring | 3 colors | same | pass |
Result: **PASS**. Proper coloring (no adjacent same color); greedy meets the optimum here but is not optimal
in general (stated in limits). Teaching source: MIT 6.042J "Graph Theory and Coloring" (Fall 2010 L6 / 6.1200J S24 L11).
