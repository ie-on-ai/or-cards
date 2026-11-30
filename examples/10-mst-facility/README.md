# Card 10: Minimum spanning tree

Every tool and sensor must be linked so that the whole set stays connected, with the least total cable; a minimum
spanning tree picks the cheapest set of links with no loop. The card computes it on a 6-node layout graph with
Kruskal's algorithm and checks the total with Prim's algorithm, rustworkx and a brute force over all 5-edge subsets.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card10   # Rust counterpart (petgraph); stored output: rust/output-card10.txt
```

## Result

- Kruskal tree `[(0, 2), (1, 2), (1, 3), (3, 4), (4, 5)]`, total 11 m (5 links, connected).
- rustworkx 11 m, Prim 11 m, brute force over the 5-edge subsets 11 m.

## Checked by

Kruskal, Prim, rustworkx, the brute force over 126 five-edge subsets and the Rust min_spanning_tree all give 11 m. A
minimum spanning tree minimises total length only, not the longest path or redundancy. See [VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/10.md](../../summaries/10.md)
