# Card 11: Max-flow / min-cut

How many wafers per hour can flow from the stocker to the line through shared tools? Max-flow gives the ceiling and
the minimum cut names the bottleneck link that sets it; by the max-flow min-cut theorem the two numbers are always
equal, which the card shows on a 5-node network.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card11   # Rust counterpart (petgraph); stored output: rust/output-card11.txt
```

## Result

- Max-flow stocker -> line: 12 wafers/hr, with flows
  `{(0, 1): 10, (0, 2): 2, (1, 2): 2, (1, 3): 8, (2, 3): 4, (3, 4): 12}`.
- Min-cut value 12; `S=[0, 1, 2, 3]`, cut links `[(3, 4, 12)]`: the 3->4 link is the bottleneck.
- Hand augmenting paths: 0-1-3-4 (8) + 0-2-3-4 (4) = 12.

## Checked by

Max-flow = min-cut = the hand augmenting-path sum = 12, and the Rust ford_fulkerson gives 12. The hand sum is one
valid augmenting-path accounting; NetworkX's flow decomposition differs but also totals 12. See
[VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/11-maxflow-line-capacity/demo.py/wasm)
- Summary (English): [../../summaries/11.md](../../summaries/11.md)
- Followed by [card 14](../14-network-flow-model/) (network-flow modelling)
