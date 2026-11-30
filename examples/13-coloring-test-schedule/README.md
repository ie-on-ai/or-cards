# Card 13: Graph coloring

Some test operations conflict, because they need the same handler or fixture, and cannot share a time slot; coloring
gives each operation a slot so that conflicting ones differ, and fewer colors mean fewer slots. The card colors a
5-node conflict graph with greedy DSATUR and compares the result with the brute-force chromatic number.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card13   # Rust counterpart (petgraph); stored output: rust/output-card13.txt
```

## Result

- NetworkX DSATUR: `{0: 0, 2: 1, 1: 2, 3: 0, 4: 1}`, 3 slots, proper = True.
- rustworkx: `{0: 0, 2: 1, 1: 2, 4: 1, 3: 0}`, 3 slots, proper = True.
- Brute-force chromatic number = 3, so greedy is optimal on this graph.

## Checked by

NetworkX, rustworkx and the Rust dsatur_coloring all use 3 slots with no conflict sharing a slot, and the brute force
confirms that 3 is the minimum. Greedy meets the optimum on this graph only. See [VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/13.md](../../summaries/13.md)
