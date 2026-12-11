# Card 9: Strongly connected components

In a re-entrant flow a lot visits the same tools again; a strongly connected component (SCC) is a group of tools
that all feed back into one another, a loop. The card splits a 7-node directed tool flow into its SCCs to separate
the loops from the one-way steps.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card09   # Rust counterpart (petgraph); stored output: rust/output-card09.txt
```

## Result

- 4 SCCs: `[[0], [1, 2], [3, 4, 5], [6]]`: the two re-entrant loops 1 <-> 2 and 3 <-> 4 <-> 5, plus the one-way
  start and end.
- rustworkx and the hand Kosaraju give the same 4 SCCs.

## Checked by

NetworkX, rustworkx, the hand Kosaraju (finish order, then DFS on the transpose) and the Rust kosaraju_scc all give
[[0], [1, 2], [3, 4, 5], [6]]. An SCC shows mutual reachability only, not flow volume or timing. See
[VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/09.md](../../summaries/09.md)
