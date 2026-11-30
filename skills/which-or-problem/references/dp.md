# Dynamic programming cards

Cards 16 and 17.

Check pattern: a hand-filled DP table or a closed form, a brute force over the small grid, and for card 17 a simulation of the DP policy.
Page links are the public card pages; folder links are the public example folders. Equations are copied from each folder's README.

## Card 16: Shortest paths as DP (Bellman-Ford)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-16/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/16-dp-shortest-paths
- Shop-floor shape: Follows card 8. The least-net-cost path through process and test steps when one transition gives a recovery credit (a negative cost), with a negative-cycle flag.

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- The hand DP table, NetworkX, rustworkx, a brute force over all simple paths and the Rust bellman_ford ([`rust/examples/card16.rs`](https://github.com/ie-on-ai/or-cards/blob/main/rust/examples/card16.rs) in the repository) all give 5; the table settles by k = 3.
- NetworkX `dijkstra_path_length` raises on the negative cost, and `bellman_ford_path_length` raises `NetworkXUnbounded` on the negative cycle (A->B added with cost 1: cycle sum -2). The Rust run also detects the negative cycle.

### Limits (from the card summary)

- A negative cycle means no finite optimum; the card flags it and does not solve it.
- Single-source shortest path, not a fleet schedule.

## Card 17: Inventory and safety stock

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-17/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/17-inventory
- Shop-floor shape: (A) How much to make for one season before demand is known (newsvendor); (B) when and how much to order over 6 periods with a fixed order cost (dynamic programme).

### Model (from the folder README)

**A. Newsvendor.** Demand $D \sim N(\mu, \sigma^2)$ with $\mu = 100$, $\sigma = 20$; unit cost $c = 4$, price
$p = 10$, salvage $v = 1$. The decision is the quantity $Q$.

$$
\begin{aligned}
\max_{Q \ge 0} \ \mathbb{E}[\Pi(Q)] &= p \ \mathbb{E}[\min(D, Q)] + v \ \mathbb{E}[(Q - D)^{+}] - c Q && \text{(expected profit)} \\
F(Q^{\ast}) &= \frac{p - c}{(p - c) + (c - v)} = \mathrm{CR} && \text{(critical ratio)} \\
Q^{\ast} &= \mu + \sigma \ \Phi^{-1}(\mathrm{CR}) && \text{(closed form)}
\end{aligned}
$$

**B. Periodic review with a fixed order cost.** Periods $t = 1, \dots, 6$; $x$ is the inventory position at the start
of a period (negative = backlog), $y \ge x$ the position after ordering (decision). Demand per period $\pi_d$ is
Poisson(5), cut at $d_{\max} = 25$ with the remaining mass added to the last value; fixed cost $K = 20$, unit cost
$c_u = 2$, holding $h = 1$, backlog $b = 5$ per unit and period; positions are clipped to the grid $[-40, 40]$.

$$
\begin{aligned}
V_{7}(x) &= 0 && \text{(terminal value)} \\
V_t(x) &= \min_{y \in \lbrace x, \dots, 40 \rbrace} \Bigl\lbrace K \ \mathbf{1}[y \gt x] + c_u (y - x) + G_t(y) \Bigr\rbrace && \text{(Bellman)} \\
G_t(y) &= \sum_{d=0}^{d_{\max}} \pi_d \Bigl[ h (y - d)^{+} + b (d - y)^{+} + V_{t+1}\bigl( \mathrm{clip}(y - d) \bigr) \Bigr] && \text{(expected cost after ordering)}
\end{aligned}
$$

The policy found is read as "order up to $S_t$ when $x \le s_t$, otherwise do not order".

No optimisation solver is called: `model.py` uses SciPy 1.18.1 (`norm.ppf` for the closed form, `quad` for the
expected profit), 10^6 NumPy Monte Carlo draws, and a hand-written backward DP.

### Check pattern (from VERIFY.md)

- A: a brute force over integer Q from 0 to 200 (by integration and by 10^6 Monte Carlo draws) gives 109, the integer next to the closed form 108.615.
- B: 200000 simulated 6-period runs of the DP policy give 144.692 +- 0.088 against the DP's 144.667.
- The simulation reuses the DP's own policy and demand model, so it checks the arithmetic, not the assumptions.

### Limits (from the card summary)

- The simulation does not test whether the model's assumptions fit reality.
- Demand distributions and costs are assumed values. Estimating a real demand distribution, lead-time delay, several items and supply limits are not covered.
- A is one decision. Normal demand can go negative and was cut at 0 in the simulation.
- Solved on an inventory grid from -40 to 40 with orders of at most 40 units; the state space grows quickly with items and periods.
