# Card 22: Shadow-price validity ranges (HiGHS ranging), on the bumping-line kit

The planning LP says one more hour a day of bump plating is worth 73.01 profit a day and one more stepper hour 24.37,
but for how many hours does that hold, which tool group takes over beyond it, and is the answer the same on a panel
line? The card builds the product-mix LP from the shared synthetic bumping-line kit (3 products, 13 tool groups),
reads every shadow price and its validity range with HiGHS ranging, re-solves just past each range end, and repeats
the analysis for a panel-line variant.

## Model

Products $j \in \lbrace \mathrm{CUP}, \mathrm{SNB}, \mathrm{RDL2} \rbrace$, tool groups $i$ (the kit's 13);
$x_j$ is the lots per day of product $j$ (decision variable).

$$
\begin{aligned}
\max_{x}\quad & \sum_{j} p_j x_j && \text{(total profit per day)} \\
\text{s.t.}\quad & \sum_{j} h_{ij} x_j \le c_i && \forall i \quad (\mathrm{hours}_i) \\
& 0 \le x_j \le u_j && \forall j \quad \text{(orders)}
\end{aligned}
$$

Profit per lot $p$ = 110, 100, 200 and order ceilings $u$ = 12, 8, 7 lots/day are assumed (they are not in the kit).
From the kit: $h_{ij}$ adds up every visit of product $j$'s route to group $i$ (process time divided by the batch
size, plus the stepper's setup share, plus PM counted in wafers or kWh), in hours per lot; $c_i$ is
tools x 24 h x MTBF / (MTBF + MTTR) minus PM counted in hours, in hours per day. `output.txt` part A prints the
13 x 3 table.

The range of a shadow price comes from the optimal basis $B$ (products strictly between 0 and their ceiling, plus the
slacks of the non-binding rows). When $c_i$ moves by $t$, the basic values move along a line, and the price $y_i$ of
row $\mathrm{hours}_i$ holds while all of them stay within their bounds:

$$
\begin{aligned}
u_B(t) &= u_B^{0} + t \ d_i, \qquad d_i = B^{-1} e_i && \text{(basic values move linearly)} \\
[t_{\min}, t_{\max}] &= \bigl\lbrace t : 0 \le u_B^{0} + t \ d_i \le \bar u_B \bigr\rbrace && \text{(range of the shadow price)} \\
z(c_i + t) &= z + y_i t \quad \text{for } t \in [t_{\min}, t_{\max}] && \text{(profit inside the range)}
\end{aligned}
$$

$\bar u_B$ holds the order ceilings of basic products ($\infty$ for slacks). The panel-line variant is the same LP
with $h_{ij}$ in wafer-equivalent lots (packages / (1473 x 25)), where a 515 x 510 mm panel holds $r$ = 5929 / 1473 =
4.025 times the packages of a 300 mm wafer: exposure (EXP) and inspection (INS) keep their time per package; every
other step keeps its time per panel and the stepper's setup its time per lot visit, so their hours per
wafer-equivalent lot are divided by $r$; PM counted in wafers or kWh stays the same per package, and $c_i$ is
unchanged. Which of these rules come from the cited papers and which are assumed is listed in the summary.

`model.py` writes the LP in discopt 0.12.0 (rows `hours_<group>`), exports it as `.mps`, and reads plan, prices and
ranges from HiGHS 1.16.0 (`Highs.getRanging()`) on that file; discopt's own solve, a direct HiGHS build, SciPy
`linprog` and NumPy are the checks.

## Run

```
bash run.sh            # prints what output.txt holds (reads ../../kits/bumping-line/line.json)
```

## Result

- Wafer line: `plan CUP 7.49, SNB 8.0, RDL2 5.94 lots/day (total 21.43); profit 2811.87 per day`; binding groups EXP
  (stepper) and PLB (bump plating).
- PLB: shadow price 73.01 per extra hour a day, holds for 21.19 .. 27.18 h/day (now 22.64: may fall 1.45, may rise
  4.54). Past the upper end only EXP binds (price 38.1); past the lower end PLB (92.7) and CUR (28.94) bind.
- EXP: 24.37, holds for 21.87 .. 47.2 h/day (now 46.03: may fall 24.16, may rise 1.17); past the upper end PLB and CUR
  bind and the profit stays at 2840.42.
- Panel line: `plan CUP 12.0, SNB 8.0, RDL2 6.13 lots/day (total 26.13); profit 3346.66 per day`; only EXP binds,
  price 42.68 for 17.29 .. 50.09 h/day; PLB is not binding.

## Checked by

The dual LP in SciPy (objective 2811.87 = primal, all 13 prices), basis algebra in NumPy (every range end), re-solves
0.01 inside and outside every range end (slope inside = the shadow price, outside different), a direct HiGHS build,
and a hand derivation in exact fractions for a reduced case (prices 73.01 and 24.37, ranges 21.19 .. 27.18 and
21.87 .. 47.20) all agree with HiGHS ranging. See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/22-shadow-price-ranges/demo.py/wasm)
- Summary (Korean): [../../summaries/22.md](../../summaries/22.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Kit: [../../kits/bumping-line/](../../kits/bumping-line/)
- Follows [card 1](../01-product-mix/) (product mix and shadow prices)
