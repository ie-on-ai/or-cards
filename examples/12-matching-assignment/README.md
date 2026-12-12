# Card 12: Bipartite matching

Each job can run on only some machines and a machine takes one job; a maximum matching places the most jobs. A naive
first-come assignment can leave a job unplaced even when a better assignment exists, and the card shows that on
4 jobs and 4 machines.

## Model

A bipartite graph with jobs $J = \lbrace 0, 1, 2, 3 \rbrace$, machines $M = \lbrace 4, 5, 6, 7 \rbrace$ and the
allowed pairs $E = \lbrace (0,4), (0,5), (1,4), (2,5), (2,6), (3,6), (3,7) \rbrace$. $x_e = 1$ if pair $e$ is used.

$$
\begin{aligned}
\max_{x}\quad & \sum_{e \in E} x_e && \text{(jobs placed)} \\
\text{s.t.}\quad & \sum_{e \ni v} x_e \le 1 && \forall v \in J \cup M \quad \text{(one machine per job, one job per machine)} \\
& x_e \in \lbrace 0, 1 \rbrace && \forall e \in E
\end{aligned}
$$

The naive rule takes the jobs in order $0, 1, 2, 3$ and gives each the first allowed machine still free.

`model.py` does not build this programme; it calls NetworkX 3.7 `bipartite.maximum_matching` (Hopcroft-Karp,
$O(E \sqrt{V})$), and checks it with
rustworkx 0.18.1 `max_weight_matching(max_cardinality=True)` and a brute force for the largest set of pairs with no
shared job or machine.

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card12   # Rust counterpart (petgraph); stored output: rust/output-card12.txt
```

## Result

- Maximum matching: 4 jobs placed, `[(0, 5), (1, 4), (2, 6), (3, 7)]`.
- rustworkx: size 4; brute force: size 4.
- Naive first-come rule: 3 jobs, `{0: 4, 2: 5, 3: 6}` (job 0 takes machine 4 and blocks job 1).

## Checked by

NetworkX, rustworkx, the brute force and the Rust maximum_matching all give 4; the greedy rule places 3. This is
maximum cardinality (a count), not a minimum-cost assignment. See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/12-matching-assignment/demo.py/wasm)
- Summary (English): [../../summaries/12.md](../../summaries/12.md)
- Followed by [card 14](../14-network-flow-model/) (assignment with costs, as an LP)
