# Card 15: Material-handling routing (VRP)

Carriers or AMRs arrive late or run empty: which carrier serves which stops, in what order, when a load limit keeps
one carrier from taking every stop? The card solves this capacitated vehicle routing problem (1 depot, 2 carriers)
with OR-Tools routing heuristics on 8 and 12 stops and checks the answers against exact methods.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- 8 stops (total demand 23, capacity 14): both strategies 324; Held-Karp 324; brute force 324
  `([4, 1, 7, 3, 8], [5, 2, 6])`.
- 12 stops (total demand 34, capacity 21): both strategies 331; Held-Karp 331.
- Every returned route visits each stop once, starts and ends at the depot, stays within capacity, and its distance
  equals the reported cost.

## Checked by

The exact Held-Karp DP gives the same optima as both OR-Tools strategies on both instances, and at 8 stops so does
the brute force over all 8! = 40 320 orders x 9 cut points (not run at 12 stops: 12! is too big). OR-Tools routing is a heuristic and gives no optimality proof: agreement here
is evidence on small instances, not a guarantee. See [VERIFY.md](VERIFY.md).

## More

- Summary (Korean): [../../summaries/15.md](../../summaries/15.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Follows [card 8](../08-dijkstra-oht/) (Dijkstra)
