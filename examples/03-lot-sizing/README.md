# Card 3: Lot sizing with setups

Every changeover costs a setup, so big lots save setups but hold stock longer, and small lots do the opposite: in
which of 8 weeks should one product be made, and how much, so that setup plus holding cost is least? The card solves
this as a MIP, compares it with the simple rule of producing every week, and adds a variant with a capacity of
90 units per week.

## Model

Weeks $t = 1, \dots, 8$ with $I_0 = 0$. Decision variables: output $x_t$, end-of-week stock $I_t$, and $y_t = 1$ if
there is a setup in week $t$.

$$
\begin{aligned}
\min_{x, I, y}\quad & \sum_{t} \left( S y_t + H I_t \right) && \text{(setup + holding cost)} \\
\text{s.t.}\quad & I_{t-1} + x_t = D_t + I_t && \forall t \quad (\mathrm{balance}_t) \\
& x_t \le M_t y_t && \forall t \quad (\mathrm{link}_t) \\
& x_t \ge 0, \quad I_t \ge 0 && \forall t \\
& y_t \in \lbrace 0, 1 \rbrace && \forall t
\end{aligned}
$$

Demand $D_t$ = 20, 50, 10, 50, 50, 10, 20, 40 (total 250), setup cost $S = 100$, holding cost $H = 1$ per unit-week.
The big-M is the remaining demand $M_t = \sum_{u \ge t} D_u$; in the capacitated variant $M_t = 90$, so the link row
is also the capacity limit. For the LP relaxation $y_t$ runs over $[0, 1]$, once with the remaining demand as $M_t$
and once with $M_t = 1000$.

The uncapacitated case is checked with the Wagner-Whitin dynamic programme, where $f_j$ is the cheapest cost of
weeks $j$ to 8 starting with empty stock, and production in week $j$ covers weeks $j$ to $k-1$:

$$
f_9 = 0, \qquad f_j = \min_{k = j+1, \dots, 9} \Bigl( S + H \sum_{u=j}^{k-1} (u - j) D_u + f_k \Bigr)
$$

`model.py` writes the MIP in discopt 0.12.0 and solves it with discopt's own `solve()` (gap tolerance 0); checks:
the exported `.mps` in HiGHS 1.16.0 and in SCIP (pyscipopt 6.3.0), the same model in PuLP 4.2.0 (HiGHS and
SCIP_PY), the DP above, and a brute force over all 2^8 setup patterns for the capacitated variant.

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- Optimum: cost 480.0, plan `[80, 0, 0, 110, 0, 0, 60, 0]` (setups in weeks 1, 4, 7), gap 0.0.
- Producing every week costs 800.0, `gap vs optimum = 66.7%`.
- Capacity 90 per week: cost 520.0 (discopt plan `[80, 0, 0, 50, 60, 0, 60, 0]`; the brute force finds another plan
  of the same cost, `[80, 0, 0, 50, 80, 0, 0, 40]`).
- LP relaxation bound: 253.992165 with the remaining demand as big-M, 25.0 with big-M = 1000 (true optimum 480).

## Checked by

The Wagner-Whitin DP, the exported `.mps` in HiGHS and SCIP, and PuLP + HiGHS / SCIP_PY all give 480 with the same
plan in every variable; the brute force over 2^8 setup patterns confirms 520 for the capacitated variant (an
alternative optimum). Eight weeks is too small to show how the time limit and gap behave on larger models. See
[VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/03-lot-sizing/demo.py/wasm)
- Summary (Korean): [../../summaries/03.md](../../summaries/03.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
