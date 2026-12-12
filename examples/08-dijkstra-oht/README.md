# Card 8: Dijkstra shortest path

A carrier moves between tools and each segment takes a number of seconds; Dijkstra finds the fastest route from the
stocker to the destination tool, as long as no travel time is negative. The card computes the route on a 6-node bay
graph and checks it with rustworkx and a brute force over all simple paths.

## Model

An undirected bay graph with nodes $S, A, B, C, D, E$ and travel times $w_{uv} \ge 0$ in seconds: S-A 7, S-B 9,
S-E 14, A-B 10, A-C 15, B-C 11, B-E 2, C-D 6, E-D 9. Dijkstra computes

$$
d(S) = 0, \qquad d(v) = \min_{u : \lbrace u, v \rbrace \in E} \bigl( d(u) + w_{uv} \bigr) \quad (v \ne S), \qquad w_{uv} \ge 0
$$

by settling nodes in order of increasing $d$ with a heap, in $O((V + E) \log V)$. The brute-force check is the
cheapest of all simple paths from S to D.

`model.py` uses NetworkX 3.7 `dijkstra_path` and `dijkstra_path_length`, and checks them with rustworkx 0.18.1
`graph_dijkstra_shortest_path_lengths` and NetworkX `all_simple_paths`.

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card08   # Rust counterpart (petgraph); stored output: rust/output-card08.txt
```

## Result

- Fastest route: `['S', 'B', 'E', 'D'], 20 s` (9 + 2 + 9).
- rustworkx: S->D = 20.0 s; brute force over all simple paths: `['S', 'B', 'E', 'D'], 20 s`.

## Checked by

NetworkX, rustworkx and the brute force all give 20 s, and so does the Rust dijkstra. Dijkstra needs non-negative
travel times; with a negative one, Bellman-Ford is needed. See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/08-dijkstra-oht/demo.py/wasm)
- Summary (English): [../../summaries/08.md](../../summaries/08.md)
- Followed by [card 14](../14-network-flow-model/) (network-flow modelling) and [card 15](../15-material-routing/)
  (material-handling routing); [card 16](../16-dp-shortest-paths/) (Bellman-Ford) links back to this card
