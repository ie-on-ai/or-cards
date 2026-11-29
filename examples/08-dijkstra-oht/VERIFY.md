# VERIFY - card 8, Dijkstra OHT route
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic bay graph, seconds.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX Dijkstra S->D | S-B-E-D, 20 s | brute force | - |
| (b) rustworkx graph_dijkstra_shortest_path_lengths | 20 s | same | pass |
| (c) brute force cheapest simple path | S-B-E-D, 20 s | same | pass |
| Rust card08 dijkstra | 20 s | same | pass |
Result: **PASS**. 9+2+9 = 20. Dijkstra requires non-negative weights (stated in the card's limits).
