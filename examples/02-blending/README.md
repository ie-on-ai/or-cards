# Card 2: Blending / recipe ratios

Three raw materials are mixed into a 100 kg batch that must hold at least 40 % active content and at most 2.5 %
impurity, and the question is the cheapest recipe that meets the spec. Because a tighter spec costs more, the card
also reads what relaxing each spec would save (its shadow price).

## Model

Materials $j \in \lbrace A, B, C \rbrace$; $x_j$ is the kg of material $j$ in the batch (decision variable).

$$
\begin{aligned}
\min_{x}\quad & \sum_{j} c_j x_j && \text{(total cost)} \\
\text{s.t.}\quad & \sum_{j} x_j = T && \text{(total)} \\
& \sum_{j} a_j x_j \ge a_{\min} && \text{(content spec)} \\
& \sum_{j} q_j x_j \le q_{\max} && \text{(impurity spec)} \\
& x_j \ge 0 && \forall j
\end{aligned}
$$

| | A | B | C |
|---|---:|---:|---:|
| cost per kg $c_j$ | 2 | 5 | 4 |
| active content per kg $a_j$ | 0.20 | 0.60 | 0.40 |
| impurity per kg $q_j$ | 0.05 | 0.01 | 0.04 |

$T = 100$ kg, $a_{\min} = 40$ kg, $q_{\max} = 2.5$ kg. With the total fixed, the weighted averages become linear
rows, so blending is an LP. The shadow price of a spec row is read as a price: for the content spec the extra cost
of one more kg demanded, for the impurity limit the cost saved per extra kg allowed.

`model.py` writes the LP in discopt 0.12.0 (rows `total`, `content_spec`, `impurity_spec`) and solves it with
discopt's own `solve()`; the exported `.mps` is solved again in HiGHS 1.16.0, and the same data in SciPy `linprog`.

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- Cheapest recipe: `kg A,B,C = [37.5 62.5  0. ]  cost = 387.5`, with `content = 45.0  impurity = 2.5`: the
  impurity limit binds, the content spec has slack.
- Shadow prices: content spec 0.0, impurity spec 75.0.
- Re-solves: impurity limit +0.1 kg changes the cost by -7.5 (= 75 x 0.1); content spec +1 kg changes it by 0.0.

## Checked by

A hand solve (impurity binds, C = 0: A = 37.5, B = 62.5, cost 387.5), an exact enumeration of all vertices, the
exported `.mps` in HiGHS and SciPy all agree on the kg, the cost and both prices. The price 75 holds only for a small
step: VERIFY.md records it from 2.5 kg to 3.0 kg, and at 3.5 kg the plan changes to 50/50 (cost change -37.5, not
-75). See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/02-blending/demo.py/wasm)
- Summary (Korean): [../../summaries/02.md](../../summaries/02.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by [card 23](../23-pooling/) (pooling through a shared tank)
