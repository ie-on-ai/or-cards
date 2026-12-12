# Card 1: Product mix under capacity

Products A, B and C share the hours of three machine groups, and the orders exceed what the line can run: which mix
earns the most, and how much more profit would one extra hour on the bottleneck group bring? The card solves the
product-mix LP and reads the shadow price of every group's hours, which puts a number on overtime or outsourcing.

## Model

Products $j \in \lbrace A, B, C \rbrace$, machine groups $i \in \lbrace 1, 2, 3 \rbrace$; $x_j$ is the number of
units of product $j$ (decision variable).

$$
\begin{aligned}
\max_{x}\quad & \sum_{j} p_j x_j && \text{(total profit)} \\
\text{s.t.}\quad & \sum_{j} h_{ij} x_j \le c_i && \forall i \quad (\mathrm{group}_i) \\
& x_j \ge 0 && \forall j
\end{aligned}
$$

| | A | B | C | hours available $c_i$ |
|---|---:|---:|---:|---:|
| group 1: hours per unit $h_{1j}$ | 2 | 1 | 3 | 100 |
| group 2: hours per unit $h_{2j}$ | 1 | 2 | 2 | 80 |
| group 3: hours per unit $h_{3j}$ | 3 | 1 | 1 | 90 |
| profit per unit $p_j$ | 40 | 30 | 50 | |

The shadow price $y_i$ of group $i$ is the dual value of row $\mathrm{group}_i$: the profit gained per extra hour.
The prices solve the dual LP, which `model.py` also solves as a check:

$$
\min_{y \ge 0} \ \sum_i c_i y_i \quad \text{s.t.} \quad \sum_i h_{ij} y_i \ge p_j \quad \forall j
$$

`model.py` writes the LP in discopt 0.12.0 (rows `group1` to `group3`) and solves it with discopt's own `solve()`;
the same model is solved again from its exported `.mps` file in HiGHS 1.16.0, in SciPy `linprog` and in PuLP + HiGHS.

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- Optimal plan and profit: `plan A,B,C = [20. 15. 15.]  profit = 2000.0`; all three groups are used to the hour.
- Shadow prices (profit per extra hour): `[10.  8.  4.]`; adding one hour to group 1, 2 or 3 and re-solving gains
  10.0000, 8.0000 and 4.0000.
- Dual LP: `y = [10.  8.  4.]  dual objective = 2000.0`, equal to the primal profit (strong duality).

## Checked by

A hand solve of the 3 x 3 system (all groups full) gives 20, 15, 15; the dual LP, the +1 h re-solves, SciPy and
PuLP + HiGHS give the same plan, profit and prices (PuLP's 3.9999999999999996 is float noise of 4). The plan is
non-degenerate, so the prices are unique; their validity range was not checked. See [VERIFY.md](VERIFY.md).

## On a plane: two products

`plane.py` (run by `run.sh` after `model.py`) drops product C and keeps the three groups, so each plan is a point (A, B)
on a coordinate plane: $\max\ 40A + 30B$ subject to $2A + B \le 100$, $A + 2B \le 80$, $3A + B \le 90$, $A, B \ge 0$.

![The feasible region of three machine groups' hours, with four corners; the equal-profit lines 1,200 and 1,700; the best plan A 20, B 30 at a corner; the simplex moves (0, 0) to (30, 0) to (20, 30)](figures/plane-en.png)

- The feasible region has four corners: (0, 0), (30, 0), (20, 30) and (0, 40), with profits 0, 1,200, 1,700 and 1,200. The best
  plan is the corner (20, 30), profit 1,700; group 1 has 30 h spare, so its shadow price is 0, and groups 2 and 3 are
  worth 10 per hour each.
- HiGHS's dual simplex and its interior point method give the same plan. A hand-written tableau simplex with Dantzig's
  rule (the product with the largest profit per unit enters) moves (0, 0) -> (30, 0) -> (20, 30): two moves.
- Fractional against whole units: one extra hour on group 2 gives the LP plan A 19.8, B 30.6 and 10 more profit. With
  whole units only (every whole plan tried), +1 h and +2 h earn nothing, +3 h earns 20 and +5 h earns 50, never more
  than the LP and equal to it at +0 h and +5 h. A shadow price is a per-hour value when fractional units are allowed.
- Checked without HiGHS: every corner listed and compared, the hand-written walk, and the whole-unit search; see the
  second table of [VERIFY.md](VERIFY.md). The figure is drawn by [figures/make_plane.py](figures/make_plane.py) from
  `plane.py`'s results (Korean version `figures/plane-ko.png`).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/01-product-mix/demo.py/wasm)
- Summary (Korean): [../../summaries/01.md](../../summaries/01.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by [card 22](../22-shadow-price-ranges/) (shadow-price validity ranges)
