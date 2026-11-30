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

## More

- Summary (Korean): [../../summaries/01.md](../../summaries/01.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by [card 22](../22-shadow-price-ranges/) (shadow-price validity ranges)
