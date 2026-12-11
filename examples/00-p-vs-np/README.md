# Card 0: P vs NP: tractable vs hard

Sending a carrier to one tool is a shortest-path problem (in P): a fast exact algorithm, Dijkstra, solves it even
for hundreds of tools. Sending it to visit every tool once and return is the travelling salesman problem (TSP,
NP-hard), where brute force over all tours grows factorially; the card times both and checks each answer with a
second exact method.

## Model

**Shortest path (P side).** An undirected graph $G = (V, E)$ with integer weights $w_{uv} \ge 0$ and a source $s$.
Dijkstra computes the distances

$$
d(s) = 0, \qquad d(v) = \min_{u : \lbrace u, v \rbrace \in E} \bigl( d(u) + w_{uv} \bigr) \quad (v \ne s)
$$

The check takes the cheapest of all simple paths from $s$ to $t$:
$d(t) = \min_{P} \sum_{e \in P} w_e$.

**TSP (NP-hard side).** Cities $N = \lbrace 0, \dots, n-1 \rbrace$ at random integer points $p_i$, distances
$\delta_{ij} = \lfloor \lVert p_i - p_j \rVert \rfloor$, start fixed at city 0. Brute force tries every order of the
other cities:

$$
\mathrm{OPT}_n = \min_{\pi \in \mathrm{Perm}(1, \dots, n-1)} \Bigl( \delta_{0 \pi_1} + \sum_{k=1}^{n-2} \delta_{\pi_k \pi_{k+1}} + \delta_{\pi_{n-1} 0} \Bigr), \qquad \text{number of tours} = (n-1)!
$$

The second exact method is the Held-Karp dynamic programme over subsets $S$ of cities that contain city 0:

$$
\begin{aligned}
C(\lbrace 0 \rbrace, 0) &= 0, \qquad C(S \cup \lbrace v \rbrace, v) = \min_{u \in S} \bigl( C(S, u) + \delta_{uv} \bigr) \quad (v \notin S) \\
\mathrm{OPT}_n &= \min_{u \ne 0} \bigl( C(N, u) + \delta_{u0} \bigr)
\end{aligned}
$$

`model.py` uses NetworkX 3.7 (`dijkstra_path_length`, and `all_simple_paths` for the check) and plain Python for the
brute-force TSP (`itertools.permutations`) and Held-Karp.

## Run

```
bash run.sh            # prints what output.txt holds (wall times differ by machine)
cd ../../rust && cargo run --release --example card00   # Rust counterpart (petgraph); stored output: rust/output-card00.txt
```

## Result

- Dijkstra wall time at n = 50, 100, 200, 400: 0.52, 0.25, 0.50, 2.83 ms (M5 Max). On a fixed 8-node graph:
  `Dijkstra 0->7 = 29, brute force = 29`.
- Brute-force TSP, n = 6 to 10: tours 120, 720, 5040, 40320, 362880; wall time 0.05, 0.27, 1.95, 15.80, 135.80 ms
  (5.7x to 8.6x per added city).
- n = 10: `brute force optimum = 269, Held-Karp DP = 269`.
- Brute force reaches minutes by n = 13 (an estimate from the measured time per tour, not run).

## Checked by

Dijkstra against brute force over all simple paths (29 = 29, over 110 simple paths), brute-force TSP against Held-Karp (269 = 269), and the
Rust counterpart (Dijkstra S->D = 20 on card 8's graph; TSP n = 6: 120 tours, optimum 28, the same as a Python brute
force). Wall times depend on the machine; the claim is the growth class. See [VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/00.md](../../summaries/00.md)
