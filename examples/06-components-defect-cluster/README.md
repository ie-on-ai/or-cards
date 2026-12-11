# Card 6: Connected components / union-find

Failing dies that touch form one defect cluster: a long connected cluster looks like a scratch, while isolated
single fails look like random particles. The card groups the failing dies of a 6 x 6 wafer map into connected
components and confirms the grouping with three methods.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card06   # Rust counterpart (petgraph); stored output: rust/output-card06.txt
```

## Result

- 4 clusters, sizes `[6, 1, 1, 1]`.
- The largest cluster (the scratch) is `[0, 1, 7, 8, 14, 15]`; the other three are single fails.
- rustworkx and the hand union-find give the same sizes `[6, 1, 1, 1]`.

## Checked by

NetworkX, rustworkx and the hand union-find agree on [6, 1, 1, 1], and the Rust counterpart finds 4 clusters. The
rustworkx graph must hold only the failing dies, or non-failing dies appear as extra singletons (fixed during the
check); only orthogonal contact counts, which is a modelling choice. See [VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/06.md](../../summaries/06.md)
