# Card 16: Shortest paths as DP (Bellman-Ford)

Pick the least-net-cost path through process and test steps when one transition gives a recovery credit, a negative
cost: Dijkstra cannot handle it, but Bellman-Ford can, because it builds the answer as dynamic programming over the
number of steps and it flags a negative cycle, where no cheapest path exists. The card fills the DP table by hand,
checks it with NetworkX, rustworkx and a brute force, and then adds an edge that makes a negative cycle.

## Model

A directed graph with nodes S, A, B, C, D (0 to 4) and net costs $w_{uv}$: S->A 1, S->B 2, B->A -3 (credit),
A->C 4, B->C 3, C->D 2, A->D 6. $d_k(v)$ is the cheapest cost from S to $v$ using at most $k$ edges:

$$
\begin{aligned}
d_0(S) &= 0, \qquad d_0(v) = \infty \quad (v \ne S) \\
d_k(v) &= \min\Bigl( d_{k-1}(v), \ \min_{(u, v) \in E} \bigl( d_{k-1}(u) + w_{uv} \bigr) \Bigr), \qquad k = 1, \dots, \lvert V \rvert - 1
\end{aligned}
$$

The answer is $d_{\lvert V \rvert - 1}(D)$, in $O(V E)$. A cycle whose costs sum below zero keeps paying out, so no
cheapest path exists; adding A->B = 1 makes the cycle A->B->A with $1 + (-3) = -2$.

`model.py` computes the table by hand and checks it with NetworkX 3.7 `bellman_ford_path_length` /
`bellman_ford_path`, rustworkx 0.18.1 `digraph_bellman_ford_shortest_path_lengths` and a brute force over all simple
paths; NetworkX `dijkstra_path_length` raises on the negative cost, and `bellman_ford_path_length` raises
`NetworkXUnbounded` on the negative cycle.

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card16   # Rust counterpart (petgraph); stored output: rust/output-card16.txt
```

## Result

- DP table `d[k][D] for k=0..4: [inf, inf, 7, 5, 5]`: cheapest S->D = 5.
- NetworkX path `[0, 2, 1, 4]` (S-B-A-D); the brute force finds `[0, 2, 1, 3, 4]` (S-B-A-C-D): two paths tie at 5.
- Dijkstra raises on the negative credit; with A->B = 1 added, Bellman-Ford flags the negative cycle.

## Checked by

The hand DP, NetworkX, rustworkx, the brute force and the Rust bellman_ford all give 5, and the Rust run also detects
the negative cycle. The DP table settles by k = 3. See [VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/16.md](../../summaries/16.md)
- Links back to [card 8](../08-dijkstra-oht/) (Dijkstra, the special case with non-negative costs)
