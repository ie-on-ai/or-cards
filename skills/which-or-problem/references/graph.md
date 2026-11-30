# Graph cards

Cards 5 to 15. Cards 5 to 13 are the algorithms; cards 14 and 15 are the models that build on them.

Check pattern: a second library and a hand implementation of the algorithm, and a brute force over all paths, subsets or assignments on the small instance.
Page links are the public card pages; folder links are the public example folders. Equations are copied from each folder's README.

## Card 5: Graph representation + BFS/DFS

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-05/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/05-bfs-dfs-wafer
- Shop-floor shape: Fewest hops between two dies on a wafer bin-map grid, and walking a whole region.

### Model (from the folder README)

Dies $V = \lbrace 0, \dots, 15 \rbrace$, die $(r, c)$ has index $4r + c$; edges join orthogonal neighbours:

$$
E = \bigl\lbrace \lbrace u, v \rbrace : \lvert r_u - r_v \rvert + \lvert c_u - c_v \rvert = 1 \bigr\rbrace, \qquad A_{uv} = \begin{cases} 1 & \lbrace u, v \rbrace \in E \\ 0 & \text{otherwise} \end{cases}
$$

The representation check is $N(u) = \lbrace v : A_{uv} = 1 \rbrace$ for every die, where $N(u)$ is the adjacency
list. BFS from die $s = 0$ computes the hop distance

$$
h(s) = 0, \qquad h(v) = 1 + \min_{u \in N(v)} h(u) \quad (v \ne s)
$$

level by level in $O(V + E)$; DFS visits every die reachable from $s$ once (preorder). The brute-force check is the
fewest edges over all simple paths from 0 to 15.

`model.py` uses NetworkX 3.7: `grid_2d_graph`, `single_source_shortest_path_length` (BFS), `dfs_preorder_nodes`,
`to_numpy_array` and `all_simple_paths`.

### Check pattern (from VERIFY.md)

- Brute force over all simple paths from die 0 to die 15 gives the same 6 hops; the adjacency list equals the matrix for every die.
- Rust counterpart (petgraph; [`rust/examples/card05.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card05.rs) in the repository) gives 6 hops and 16 dies.

### Limits (from the card summary)

- Brute force scales only to tiny maps. A hop count is not travel time (card 8 adds weights).
- A 4 x 4 map; larger maps were not measured.

## Card 6: Connected components / union-find

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-06/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/06-components-defect-cluster
- Shop-floor shape: Failing dies that touch form one defect cluster: a long cluster looks like a scratch, isolated fails like random particles.

### Model (from the folder README)

The 6 x 6 grid has dies $0, \dots, 35$ (index $6r + c$) and edges between orthogonal neighbours. The failing set is
a connected scratch plus three isolated fails,

$$
F = \lbrace 0, 1, 7, 8, 14, 15 \rbrace \cup \lbrace 35, 24, 5 \rbrace, \qquad E_F = \bigl\lbrace \lbrace u, v \rbrace \in E : u, v \in F \bigr\rbrace
$$

and the clusters are the classes of the relation "joined by a path of failing dies":

$$
u \sim v \iff \exists \ \text{path } u = w_0, w_1, \dots, w_k = v \ \text{ with } \lbrace w_{i-1}, w_i \rbrace \in E_F
$$

Union-find computes the same classes: every failing die starts as its own root, $p(u) = u$; each edge
$\lbrace u, v \rbrace \in E_F$ sets $p(\mathrm{find}(u)) \leftarrow \mathrm{find}(v)$, where $\mathrm{find}$ follows
$p$ to the root (with path halving). Dies with the same root form one cluster.

`model.py` uses NetworkX 3.7 `connected_components` on the failing-die graph, and checks it with rustworkx 0.18.1
`connected_components` and a hand-written union-find.

### Check pattern (from VERIFY.md)

- NetworkX, rustworkx and a hand-written union-find agree on cluster sizes [6, 1, 1, 1]; the Rust counterpart ([`rust/examples/card06.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card06.rs) in the repository) finds 4 clusters.

### Limits (from the card summary)

- Only orthogonal contact counts; diagonal contact is a modelling choice.
- The rustworkx graph must hold only the failing dies, or non-failing dies appear as extra singletons.

## Card 7: Topological sort (DAG)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-07/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/07-toposort-process-flow
- Shop-floor shape: Order recipe or process steps so each follows its prerequisites; a circular dependency means no valid order.

### Model (from the folder README)

Steps $V = \lbrace 0, \dots, 6 \rbrace$ (wafer-start, oxidation, litho, etch, implant, anneal, metrology) and
prerequisite edges $E = \lbrace 0 \to 1,\ 1 \to 2,\ 2 \to 3,\ 2 \to 4,\ 3 \to 5,\ 4 \to 5,\ 5 \to 6 \rbrace$
($u \to v$: $u$ runs before $v$). A topological order is a numbering of the steps with

$$
\mathrm{pos}(u) \lt \mathrm{pos}(v) \qquad \forall (u, v) \in E
$$

and one exists exactly when the graph has no directed cycle. Kahn's algorithm (the hand check) builds one by
repeatedly taking a step, not yet taken, with no unfinished prerequisite ($\mathcal{T}$ is the set of steps already
taken, empty at the start):

$$
v^{\ast} \in \lbrace v \notin \mathcal{T} : \deg^{-}(v) = 0 \rbrace, \qquad \mathcal{T} \leftarrow \mathcal{T} \cup \lbrace v^{\ast} \rbrace, \qquad \deg^{-}(w) \leftarrow \deg^{-}(w) - 1 \quad \forall (v^{\ast}, w) \in E
$$

`model.py` uses NetworkX 3.7 `topological_sort`, `is_directed_acyclic_graph` and `find_cycle`, and checks the order
with rustworkx 0.18.1 `topological_sort` and the hand Kahn's algorithm.

### Check pattern (from VERIFY.md)

- NetworkX, rustworkx and a hand Kahn's algorithm give orders in which every edge points forward; the Rust toposort ([`rust/examples/card07.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card07.rs) in the repository) agrees and detects the cycle.
- A topological order is not unique, so check the direction of every edge, not one fixed sequence.

### Limits (from the card summary)

- Real flows add re-entrant loops (card 9).

## Card 8: Dijkstra shortest path

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-08/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/08-dijkstra-oht
- Shop-floor shape: The fastest route for a carrier between two tools; the example is stocker S to destination D.

### Model (from the folder README)

An undirected bay graph with nodes $S, A, B, C, D, E$ and travel times $w_{uv} \ge 0$ in seconds: S-A 7, S-B 9,
S-E 14, A-B 10, A-C 15, B-C 11, B-E 2, C-D 6, E-D 9. Dijkstra computes

$$
d(S) = 0, \qquad d(v) = \min_{u : \lbrace u, v \rbrace \in E} \bigl( d(u) + w_{uv} \bigr) \quad (v \ne S), \qquad w_{uv} \ge 0
$$

by settling nodes in order of increasing $d$ with a heap, in $O((V + E) \log V)$. The brute-force check is the
cheapest of all simple paths from S to D.

`model.py` uses NetworkX 3.7 `dijkstra_path` and `dijkstra_path_length`, and checks them with rustworkx 0.18.1
`graph_dijkstra_shortest_path_lengths` and NetworkX `all_simple_paths`.

### Check pattern (from VERIFY.md)

- NetworkX, rustworkx and a brute force over all simple paths give 20 s (S-B-E-D); the Rust dijkstra ([`rust/examples/card08.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card08.rs) in the repository) also gives 20.

### Limits (from the card summary)

- Needs non-negative travel times; with a negative one use Bellman-Ford (card 16).
- One route, not a fleet schedule (card 15).

## Card 9: Strongly connected components

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-09/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/09-scc-reentrant
- Shop-floor shape: Re-entrant flow: groups of tools that all feed back into one another (loops) versus one-way steps.

### Model (from the folder README)

Tools $V = \lbrace 0, \dots, 6 \rbrace$ and flow edges
$E = \lbrace 0 \to 1,\ 1 \to 2,\ 2 \to 1,\ 2 \to 3,\ 3 \to 4,\ 4 \to 5,\ 5 \to 3,\ 5 \to 6 \rbrace$. Two tools are
in the same SCC when each can reach the other:

$$
u \leftrightarrow v \iff \left( u \rightsquigarrow v \right) \land \left( v \rightsquigarrow u \right)
$$

where $u \rightsquigarrow v$ means a directed path from $u$ to $v$; the SCCs are the classes of this relation.
Kosaraju's algorithm (the hand check) runs a DFS on $G$ to record finish order, then a DFS on the transpose
$G^{\top} = (V, \lbrace (v, u) : (u, v) \in E \rbrace)$ in reverse finish order; each tree of the second pass is one
SCC. Both passes are $O(V + E)$.

`model.py` uses NetworkX 3.7 `strongly_connected_components`, and checks it with rustworkx 0.18.1
`strongly_connected_components` and the hand Kosaraju.

### Check pattern (from VERIFY.md)

- NetworkX, rustworkx, a hand Kosaraju (finish order, then DFS on the transpose) and the Rust kosaraju_scc ([`rust/examples/card09.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card09.rs) in the repository) all give [[0], [1, 2], [3, 4, 5], [6]].

### Limits (from the card summary)

- An SCC shows mutual reachability only, not flow volume or timing; a deadlock analysis needs more than SCC alone.

## Card 10: Minimum spanning tree

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-10/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/10-mst-facility
- Shop-floor shape: Link every tool or sensor with the least total cable.

### Model (from the folder README)

An undirected layout graph $G = (V, E)$ with $\lvert V \rvert = 6$ and cable lengths $w_e$ in metres: 0-1 4, 0-2 3,
1-2 1, 1-3 2, 2-3 4, 3-4 2, 4-5 3, 3-5 6, 2-4 5.

$$
\min_{T \subseteq E} \ \sum_{e \in T} w_e \quad \text{s.t.} \quad \lvert T \rvert = \lvert V \rvert - 1, \quad (V, T) \ \text{connected}
$$

A connected set of $\lvert V \rvert - 1$ edges has no cycle, so it is a spanning tree. Kruskal's algorithm adds
edges in order of increasing length and skips any edge that would close a loop, in $O(E \log V)$. The brute force
enumerates exactly the definition above: all 126 subsets of 5 of the 9 edges, keeping the connected ones.

`model.py` uses NetworkX 3.7 `minimum_spanning_tree(algorithm="kruskal")`, and checks it with
`algorithm="prim"`, rustworkx 0.18.1 `minimum_spanning_tree` and the brute force.

### Check pattern (from VERIFY.md)

- Kruskal, Prim, rustworkx, a brute force over the 126 five-edge subsets of 9 edges and the Rust min_spanning_tree ([`rust/examples/card10.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card10.rs) in the repository) all give 11 m.

### Limits (from the card summary)

- Minimises total length only, not the longest path or redundancy; real layouts add capacity and routing constraints.

## Card 11: Max-flow / min-cut

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-11/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/11-maxflow-line-capacity
- Shop-floor shape: The throughput ceiling in wafers per hour from stocker to line through shared links, and the bottleneck link.

### Model (from the folder README)

A directed network $G = (V, A)$ with source $s = 0$ (stocker), sink $t = 4$ (line) and capacities $c_{uv}$ in
wafers per hour: 0->1 10, 0->2 5, 1->2 3, 1->3 8, 2->3 7, 3->4 12. The flow $f_{uv}$ on each link is the decision
variable.

$$
\begin{aligned}
\max_{f}\quad & \sum_{(s, v) \in A} f_{sv} && \text{(flow out of the stocker)} \\
\text{s.t.}\quad & \sum_{(u, v) \in A} f_{uv} = \sum_{(v, w) \in A} f_{vw} && \forall v \ne s, t \quad \text{(conservation)} \\
& 0 \le f_{uv} \le c_{uv} && \forall (u, v) \in A \quad \text{(capacity)}
\end{aligned}
$$

A cut is a set $S$ with $s \in S$, $t \notin S$; its value is the capacity of the links leaving $S$. The theorem
states

$$
\max_{f} \sum_{(s, v) \in A} f_{sv} \ = \ \min_{S \subset V :\ s \in S,\ t \notin S} \ \sum_{(u, v) \in A :\ u \in S,\ v \notin S} c_{uv}
$$

`model.py` does not build the LP above; it calls NetworkX 3.7 `maximum_flow` and `minimum_cut` (NetworkX's default
flow algorithm), which compute its optimum and the cut. rustworkx 0.18.1 has no s-t max-flow, so it is not used.

### Check pattern (from VERIFY.md)

- Max-flow = min-cut = the hand augmenting-path sum = 12; the Rust ford_fulkerson ([`rust/examples/card11.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card11.rs) in the repository) gives 12.
- The hand sum is one valid accounting; NetworkX's flow decomposition differs but also totals 12.

### Limits (from the card summary)

- A static capacity ceiling, not a dynamic schedule; integer capacities assumed.
- NetworkX only: rustworkx 0.18.1 has no s-t max-flow.

## Card 12: Bipartite matching

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-12/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/12-matching-assignment
- Shop-floor shape: Each job runs on only some machines and a machine takes one job: the most jobs placed.

### Model (from the folder README)

A bipartite graph with jobs $J = \lbrace 0, 1, 2, 3 \rbrace$, machines $M = \lbrace 4, 5, 6, 7 \rbrace$ and the
allowed pairs $E = \lbrace (0,4), (0,5), (1,4), (2,5), (2,6), (3,6), (3,7) \rbrace$. $x_e = 1$ if pair $e$ is used.

$$
\begin{aligned}
\max_{x}\quad & \sum_{e \in E} x_e && \text{(jobs placed)} \\
\text{s.t.}\quad & \sum_{e \ni v} x_e \le 1 && \forall v \in J \cup M \quad \text{(one machine per job, one job per machine)} \\
& x_e \in \lbrace 0, 1 \rbrace && \forall e \in E
\end{aligned}
$$

The naive rule takes the jobs in order $0, 1, 2, 3$ and gives each the first allowed machine still free.

`model.py` does not build this programme; it calls NetworkX 3.7 `bipartite.maximum_matching` (Hopcroft-Karp,
$O(E \sqrt{V})$), and checks it with
rustworkx 0.18.1 `max_weight_matching(max_cardinality=True)` and a brute force for the largest set of pairs with no
shared job or machine.

### Check pattern (from VERIFY.md)

- NetworkX, rustworkx and a brute force give 4; the Rust maximum_matching ([`rust/examples/card12.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card12.rs) in the repository) gives 4. The naive first-come greedy places only 3.

### Limits (from the card summary)

- Maximum cardinality (a count), not minimum-cost assignment (card 14 covers the weighted case).

## Card 13: Graph coloring

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-13/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/13-coloring-test-schedule
- Shop-floor shape: Conflicting test operations (same handler or fixture) into the fewest time slots.

### Model (from the folder README)

Operations $V = \lbrace 0, \dots, 4 \rbrace$ and conflicts
$E = \lbrace (0,1), (1,2), (2,0), (2,3), (3,4), (4,0) \rbrace$ (the triangle 0, 1, 2 forces 3 slots). A coloring
assigns slot $c_v$ to operation $v$, with one conflict constraint per edge; the fewest slots is the chromatic number

$$
\chi(G) = \min \Bigl\lbrace k \ : \ \exists \ c \in \lbrace 0, \dots, k-1 \rbrace^{V} \ \text{ with } \ c_u \ne c_v \ \ \forall \lbrace u, v \rbrace \in E \Bigr\rbrace
$$

The brute force tries $k = 1, 2, 3, \dots$ over all $k^5$ assignments. DSATUR is greedy: it repeatedly colors the
uncolored operation whose neighbours already use the most distinct slots (saturation degree), with the smallest slot
none of its neighbours uses. It gives a proper coloring, but its count is not optimal in general; the exact
chromatic number is NP-hard.

`model.py` uses NetworkX 3.7 `greedy_color(strategy="DSATUR")`, and checks it with rustworkx 0.18.1
`graph_greedy_color` (Saturation) and the brute force.

### Check pattern (from VERIFY.md)

- NetworkX DSATUR, rustworkx and the Rust dsatur_coloring ([`rust/examples/card13.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card13.rs) in the repository) use 3 slots with no conflict sharing a slot; a brute force over all k^5 assignments confirms 3 is the minimum.

### Limits (from the card summary)

- Greedy coloring is not optimal in general; it meets the optimum on this graph only. The exact chromatic number is NP-hard.

## Card 14: Network-flow and assignment modelling

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-14/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/14-network-flow-model
- Shop-floor shape: Follows cards 8, 11 and 12. Assignment of 6 jobs to 6 machines, transport from 2 stockers to 3 lines with lane limits, and a shortest path, all written as a min-cost flow LP.

### Model (from the folder README)

**(a) Assignment.** Jobs $j$ and machines $k$ (0 to 5); $x_{jk} = 1$ if job $j$ goes to machine $k$; $t_{jk}$ are
minutes (table below).

$$
\begin{aligned}
\min_{x}\quad & \sum_{j} \sum_{k} t_{jk} x_{jk} && \text{(total minutes)} \\
\text{s.t.}\quad & \sum_{k} x_{jk} = 1 && \forall j \quad (\mathrm{job}_j) \\
& \sum_{j} x_{jk} = 1 && \forall k \quad (\mathrm{machine}_k) \\
& 0 \le x_{jk} \le 1 && \forall j, k
\end{aligned}
$$

| $t_{jk}$ (min) | machine 0 | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|---:|
| job 0 | 57 | 41 | 44 | 54 | 38 | 48 |
| job 1 | 51 | 21 | 12 | 25 | 24 | 53 |
| job 2 | 55 | 10 | 34 | 51 | 16 | 49 |
| job 3 | 15 | 33 | 50 | 25 | 27 | 23 |
| job 4 | 45 | 22 | 59 | 32 | 33 | 35 |
| job 5 | 39 | 37 | 35 | 59 | 50 | 49 |

(generated by `numpy.random.default_rng(7).integers(10, 60, (6, 6))`).

**(b) Transport (min-cost flow).** Arcs $a \in A$ with tail, head, capacity $\mathit{cap}_a$ and unit cost $c_a$:
(0, 2, 25, 4), (0, 3, 25, 6), (0, 4, 25, 9), (1, 2, 20, 5), (1, 3, 30, 3), (1, 4, 20, 7). Supplies
$s = (40, 30, -20, -30, -20)$ for nodes 0 to 4 (demand is negative). $f_a$ is the flow on arc $a$.

$$
\begin{aligned}
\min_{f}\quad & \sum_{a \in A} c_a f_a && \text{(total cost)} \\
\text{s.t.}\quad & \sum_{a : \mathrm{tail}(a) = u} f_a - \sum_{a : \mathrm{head}(a) = u} f_a = s_u && \forall u \quad (\mathrm{balance}_u) \\
& 0 \le f_a \le \mathit{cap}_a && \forall a \in A
\end{aligned}
$$

**(c) Shortest path as one unit of flow.** $A'$ holds both directions of each of the 9 floor edges (18 arcs) with
lengths $w_a$ in metres: S-A 7, S-B 9, S-F 14, A-B 10, A-C 15, B-C 11, B-F 2, C-D 6, F-D 9. $b_S = 1$, $b_D = -1$, and
$b_u = 0$ elsewhere; $y_a = 1$ if the path uses arc $a$.

$$
\begin{aligned}
\min_{y}\quad & \sum_{a \in A'} w_a y_a && \text{(total length)} \\
\text{s.t.}\quad & \sum_{a : \mathrm{tail}(a) = u} y_a - \sum_{a : \mathrm{head}(a) = u} y_a = b_u && \forall u \quad (\mathrm{balance}_u) \\
& 0 \le y_a \le 1 && \forall a \in A'
\end{aligned}
$$

All three are special cases of min-cost flow: with whole-number supplies, demands and capacities the basic solutions
are whole numbers, so (a) and (c) are solved as LPs without integrality constraints. VERIFY.md notes that this
property is true here but was not tested separately; the run checks that the LP answers of (a) and (c) are 0 or 1.

`model.py` writes the three LPs in discopt 0.12.0 and solves them with discopt's own `solve()`; checks: OR-Tools
9.15.6755 (`linear_sum_assignment`, `min_cost_flow`), NetworkX 3.7 (network simplex, Dijkstra, all simple paths), a
brute force over the 720 assignments, and each exported `.mps` in HiGHS 1.16.0.

### Check pattern (from VERIFY.md)

- OR-Tools (`linear_sum_assignment`, `min_cost_flow`), NetworkX (network simplex, Dijkstra, all simple paths), a brute force over the 720 assignments and each exported `.mps` in HiGHS agree on the totals and on every variable.
- By hand (b) costs 20 x 4 + 20 x 9 + 30 x 3 = 350. The run checks that the LP answers of (a) and (c) are 0 or 1.

### Limits (from the card summary)

- The (b) check uses a second solver, which is not a proof of optimality. The brute force on (a) scales only to about 10 jobs.
- That the flow LP gives whole numbers was not tested separately; the run checks only that these answers are whole. Lot sizes or setups break the property (card 3).
- Small synthetic example: no travel-time uncertainty, breakdowns or job order.

## Card 15: Material-handling routing (VRP)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-15/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/15-material-routing
- Shop-floor shape: Follows card 8. Which carrier serves which stops, in what order, when a load limit stops one carrier taking every stop (1 depot, 2 carriers, 8 and 12 stops).

### Model (from the folder README)

Depot $0$, stops $S = \lbrace 1, \dots, n \rbrace$, vehicles $v \in \lbrace 1, 2 \rbrace$. $d_{ij}$ is the rounded
straight-line distance, $q_i$ the demand of stop $i$ (1 to 5, $q_0 = 0$), and $Q$ the capacity per vehicle, 60 % of
the total demand rounded up (14 for 8 stops, 21 for 12 stops). $x_{ijv} = 1$ if vehicle $v$ goes from $i$ to $j$;
$u_i$ is the load picked up before arriving at $i$.

$$
\begin{aligned}
\min_{x, u}\quad & \sum_{v} \sum_{i \ne j} d_{ij} x_{ijv} && \text{(total distance)} \\
\text{s.t.}\quad & \sum_{v} \sum_{j \ne i} x_{ijv} = 1 && \forall i \in S \quad \text{(visit once)} \\
& \sum_{j \ne i} x_{ijv} = \sum_{j \ne i} x_{jiv} && \forall i, v \quad \text{(flow)} \\
& \sum_{j \in S} x_{0jv} \le 1 && \forall v \quad \text{(one trip per vehicle)} \\
& x_{ijv} = 1 \Rightarrow u_j = u_i + q_i && \forall i \in \lbrace 0 \rbrace \cup S,\ j \in S,\ v \quad \text{(load accumulation)} \\
& x_{i0v} = 1 \Rightarrow u_i + q_i \le Q && \forall i \in S,\ v \quad \text{(load on the way back)} \\
& u_0 = 0, \quad 0 \le u_i \le Q && \forall i \quad \text{(capacity)} \\
& x_{ijv} \in \lbrace 0, 1 \rbrace
\end{aligned}
$$

OR-Tools does not solve this MIP: it keeps a "next stop" variable per stop (`NextVar`) and a cumulative `load`
dimension with capacity $Q$ on each vehicle, and searches routes heuristically. The exact check is a Held-Karp
dynamic programme over stop subsets $R$, followed by the best split into two feasible subsets:

$$
\begin{aligned}
C(\lbrace k \rbrace, k) &= d_{0k}, \qquad C(R \cup \lbrace k \rbrace, k) = \min_{j \in R} \bigl( C(R, j) + d_{jk} \bigr) \quad (k \notin R) \\
L(R) &= \min_{j \in R} \bigl( C(R, j) + d_{j0} \bigr), \qquad L(\emptyset) = 0 \\
z^{\ast} &= \min_{R \subseteq S} \Bigl\lbrace L(R) + L(S \setminus R) \ : \ \textstyle\sum_{i \in R} q_i \le Q, \ \sum_{i \in S \setminus R} q_i \le Q \Bigr\rbrace
\end{aligned}
$$

`model.py` runs OR-Tools 9.15.6755 routing with two strategies, PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH and
SAVINGS + TABU_SEARCH, 5 s each; the Held-Karp check (8 and 12 stops) and a brute force over all orders and cut points
(8 stops) are plain Python.

### Check pattern (from VERIFY.md)

- Exact Held-Karp dynamic programme over stop subsets plus the best split into two feasible subsets gives the same optima as both OR-Tools strategies (PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH, SAVINGS + TABU_SEARCH) on both instances.
- At 8 stops a brute force over all 8! = 40 320 orders x 9 cut points agrees. It was not run at 12 stops.

### Limits (from the card summary)

- OR-Tools routing is a heuristic with no optimality proof. Agreement is evidence on small instances, not a guarantee; heuristics can miss the optimum on other problems.
- At this size OR-Tools is not needed (the exact DP solves 12 stops in 0.0 s); its use at hundreds of stops was not tested.
- No time windows, mixed pickup and delivery or several depots. Distances are rounded straight lines. Two synthetic instances, seeds not varied.
