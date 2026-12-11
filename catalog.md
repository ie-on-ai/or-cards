# OR cards: the 27 cards by algorithm family

One card per shop-floor problem shape. Card 0 is a prologue. Cards 1-21 are the core, grouped by algorithm family and
in teaching order within each family. Cards 22-26 are advanced follow-ups, each building on an earlier card. This release has cards 0-25; card 26 follows.

Each card has a runnable example in `examples/<folder>/` and a summary in `summaries/<NN>.md`. "Tools" names the
packages the example uses; "Rust" means a petgraph counterpart in `rust/examples/cardNN.rs`. Every example uses
synthetic or textbook-style numbers; cards 23 and 24 also use public benchmark files that they download at run time.

## Prologue

<!-- or:begin table:prologue -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 0 | P vs NP: tractable vs hard | complexity | a carrier route to one tool (shortest path, in P) vs visiting every tool once (TSP, NP-hard); brute-force blow-up | NetworkX, Rust | `00-p-vs-np` |
<!-- or:end table:prologue -->

## LP / MIP

<!-- or:begin table:lp-mip -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 1 | Product mix under capacity | LP | which package types take limited plating/bumping hours; shadow prices | discopt, HiGHS, SciPy, PuLP | `01-product-mix` |
| 2 | Blending / recipe ratios | LP | bath chemistry / slurry spec at least cost | discopt, HiGHS, SciPy | `02-blending` |
| 3 | Lot sizing with setups | MIP | big lots and inventory vs small lots and changeovers | discopt, HiGHS, SCIP, PuLP | `03-lot-sizing` |
| 4 | Job-shop / flow-shop scheduling | CP-SAT | orders, machines and due dates; a PM window | OR-Tools CP-SAT | `04-job-shop` |
<!-- or:end table:lp-mip -->

## Network / Graph

Algorithm cards 5-13, then the model cards 14-15 that build on them.

<!-- or:begin table:graph -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 5 | Graph representation + BFS/DFS | traversal | wafer bin-map grid; hop count, region walk | NetworkX, Rust | `05-bfs-dfs-wafer` |
| 6 | Connected components / union-find | components | defect clustering: scratch vs random particles | NetworkX, rustworkx, Rust | `06-components-defect-cluster` |
| 7 | Topological sort (DAG) | ordering | recipe/process-step ordering; circular-flow detection | NetworkX, rustworkx, Rust | `07-toposort-process-flow` |
| 8 | Dijkstra shortest path | shortest path | OHT/AMR fastest route between tools | NetworkX, rustworkx, Rust | `08-dijkstra-oht` |
| 9 | Strongly connected components | components | re-entrant flow loops; deadlock cycles | NetworkX, rustworkx, Rust | `09-scc-reentrant` |
| 10 | Minimum spanning tree | tree | least-cable tool/sensor layout | NetworkX, rustworkx, Rust | `10-mst-facility` |
| 11 | Max-flow / min-cut | flow | line-segment throughput ceiling; bottleneck link | NetworkX, Rust | `11-maxflow-line-capacity` |
| 12 | Bipartite matching | matching | job-to-machine / test-handler assignment | NetworkX, rustworkx, Rust | `12-matching-assignment` |
| 13 | Graph coloring | coloring | conflicting test operations into time slots | NetworkX, rustworkx, Rust | `13-coloring-test-schedule` |
| 14 | Network-flow and assignment modelling | min-cost flow | lots to lines transport; assignment as an LP (follows 8, 11, 12) | discopt, OR-Tools, NetworkX, HiGHS | `14-network-flow-model` |
| 15 | Material-handling routing (VRP) | routing | OHT/AMR delivery rounds with carrier capacity (follows 8) | OR-Tools routing | `15-material-routing` |
<!-- or:end table:graph -->

Card 11 uses NetworkX only: rustworkx 0.18.1 has no s-t max-flow. The Rust counterpart uses petgraph.

## DP

<!-- or:begin table:dp -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 16 | Shortest paths as DP (Bellman-Ford) | DP / shortest path | least-net-cost route with a recovery credit; negative-cycle flag (links back to 8) | NetworkX, rustworkx, Rust | `16-dp-shortest-paths` |
| 17 | Inventory and safety stock | newsvendor / DP | order-up-to levels under demand uncertainty | NumPy, SciPy | `17-inventory` |
<!-- or:end table:dp -->

## Queueing / Simulation

<!-- or:begin table:queueing -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 18 | WIP, cycle time and dispatching | queueing / simulation | WIP piles up; Little's law; FIFO vs SJF | SimPy | `18-wip-dispatching` |
| 19 | Simulation + optimization | sim-opt | buffer sizing on a line | SimPy | `19-sim-opt-buffer` |
<!-- or:end table:queueing -->

## Forecasting

<!-- or:begin table:forecasting -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 20 | Demand / volume forecasting | statistics | beat the seasonal-naive forecast on generated monthly series | statsforecast | `20-forecasting` |
<!-- or:end table:forecasting -->

## Stochastic

<!-- or:begin table:stochastic -->
| # | Card | Class | Shop-floor example | Tools | Folder |
|---|---|---|---|---|---|
| 21 | Maintenance and renewal | Markov chain | tool renewal / PM timing under failure risk | NumPy | `21-maintenance-renewal` |
<!-- or:end table:stochastic -->

## Advanced follow-ups

<!-- or:begin table:follow-ups -->
| # | Card | Follows | Family | Tools | Folder |
|---|---|---|---|---|---|
| 22 | Shadow-price validity ranges (HiGHS ranging), on the bumping-line kit | 1 | LP / MIP | discopt, HiGHS, SciPy | `22-shadow-price-ranges` |
| 23 | Pooling (Haverly, SCIP) | 2 | LP / MIP | SCIP (PySCIPOpt), SciPy | `23-pooling` |
| 24 | Wafer-fab dispatching at scale (SMT2020, PySCFabSim) | 18 | Queueing / Simulation | PySCFabSim, SciPy | `24-fab-dispatching` |
| 25 | Plating-tool PM timing with the descum q-time (MDP, value iteration; method of Geurtsen, Adan and Atan 2022), on the bumping-line kit | 21 | Stochastic | HiGHS, NumPy, SciPy | `25-plating-maintenance-qtime` |
| 26 | Buffer sizing on a back-end line (method of Adan et al. 2018, synthetic line) | 19 | Queueing / Simulation | SimPy, Numba |  |
<!-- or:end table:follow-ups -->

The bumping-line kit (`kits/bumping-line/`) is one synthetic wafer-level bumping and RDL line, shared by cards 22 and 25.
