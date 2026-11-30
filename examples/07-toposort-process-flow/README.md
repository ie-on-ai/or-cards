# Card 7: Topological sort (DAG)

Recipe steps depend on earlier steps; a topological sort gives a sequence where every step comes after all its
prerequisites, and a circular dependency means that no valid sequence exists. The card orders a 7-step process flow,
confirms the order with two more methods, and then adds one back edge to show the cycle being found.

## Model

Steps $V = \lbrace 0, \dots, 6 \rbrace$ (wafer-start, oxidation, litho, etch, implant, anneal, metrology) and
prerequisite edges $E = \lbrace 0 \to 1,\ 1 \to 2,\ 2 \to 3,\ 2 \to 4,\ 3 \to 5,\ 4 \to 5,\ 5 \to 6 \rbrace$
($u \to v$: $u$ runs before $v$). A topological order is a numbering of the steps with

$$
\mathrm{pos}(u) \lt \mathrm{pos}(v) \qquad \forall (u, v) \in E
$$

and one exists exactly when the graph has no directed cycle. Kahn's algorithm (the hand check) builds one by
repeatedly taking a step, not yet taken, with no unfinished prerequisite ($\mathcal{T}$ is the set of steps already
taken, empty at the start):

$$
v^{\ast} \in \lbrace v \notin \mathcal{T} : \deg^{-}(v) = 0 \rbrace, \qquad \mathcal{T} \leftarrow \mathcal{T} \cup \lbrace v^{\ast} \rbrace, \qquad \deg^{-}(w) \leftarrow \deg^{-}(w) - 1 \quad \forall (v^{\ast}, w) \in E
$$

`model.py` uses NetworkX 3.7 `topological_sort`, `is_directed_acyclic_graph` and `find_cycle`, and checks the order
with rustworkx 0.18.1 `topological_sort` and the hand Kahn's algorithm.

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card07   # Rust counterpart (petgraph); stored output: rust/output-card07.txt
```

## Result

- NetworkX order: wafer-start, oxidation, litho, etch, implant, anneal, metrology; every prerequisite before its step:
  True.
- rustworkx order `[0, 1, 2, 4, 3, 5, 6]` and hand Kahn order `[0, 1, 2, 3, 4, 5, 6]`: both valid.
- After adding metrology -> litho: `is DAG = False, cycle = [(2, 3), (3, 5), (5, 6), (6, 2)]`.

## Checked by

Three methods give orders in which every edge points forward, and the Rust toposort agrees and detects the cycle. A
topological order is not unique, so the check is the direction of every edge, not one fixed sequence. See
[VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/07.md](../../summaries/07.md)
