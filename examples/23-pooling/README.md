# Card 23: Pooling (Haverly, SCIP)

Three feeds are mixed into two products, but two of them first run into one shared tank whose contaminant level
depends on that day's mix, and each product has a contaminant limit: how much of each feed to buy, and how much of
the tank to send to each product, for the most profit? Because the tank's level is a ratio of flows, the rows become
bilinear and the answer depends on where a local method starts; the card solves the Haverly pooling instance from
MINLPLib globally with SCIP and shows where the simpler methods stop.

## Model

Feeds $i \in \lbrace A, B, C \rbrace$ with cost $c_i$ = 6, 16, 10 and contaminant $s_i$ = 3, 1, 2 %; products
$j \in \lbrace X, Y \rbrace$ with price $p_j$ = 9, 15, at most $D_j$ = 100, 200 units, contaminant limit
$\ell_j$ = 2.5, 1.5 %. Decision variables: $x_A, x_B$ bought into the pool, $y_j$ from C straight to product $j$,
$z_j$ from the pool to product $j$, and the pool contaminant $q$.

$$
\begin{aligned}
\min_{x, y, z, q}\quad & c_A x_A + c_B x_B + c_C \textstyle\sum_{j} y_j - \sum_{j} p_j (y_j + z_j) && \text{(cost minus revenue)} \\
\text{s.t.}\quad & x_A + x_B = \textstyle\sum_{j} z_j && \text{(pool balance)} \\
& s_A x_A + s_B x_B = q \textstyle\sum_{j} z_j && \text{(pool quality, bilinear)} \\
& y_j + z_j \le D_j && \forall j \quad \text{(product capacity)} \\
& s_C y_j + q z_j \le \ell_j (y_j + z_j) && \forall j \quad \text{(product spec, bilinear)} \\
& x_A, x_B \ge 0, \quad 0 \le y_j \le D_j, \quad 0 \le z_j \le D_j && \forall j \\
& \underline{q} \le q \le s_A && \text{(q range)}
\end{aligned}
$$

$\underline{q} = s_B = 1$ for the global solve and 2.5 for the solve restricted to a dirty pool. With $q$ fixed the
rows are linear (an LP), which gives the simpler methods the card compares:

$$
\begin{aligned}
q^{(k+1)} &= \begin{cases} \dfrac{s_A x_A^{(k)} + s_B x_B^{(k)}}{\sum_j z_j^{(k)}} & \sum_j z_j^{(k)} \gt 10^{-9} \\ q^{(k)} & \text{otherwise (no pool flow)} \end{cases}, \quad \text{stop when } \lvert q^{(k+1)} - q^{(k)} \rvert \lt 10^{-9} \text{ or after 100 iterations} && \text{(sequential LP)} \\
w_j &\text{ replaces } q z_j: \quad \max\lbrace s_B z_j, \ s_A z_j + D_j (q - s_A) \rbrace \le w_j \le \min\lbrace s_A z_j, \ s_B z_j + D_j (q - s_B) \rbrace && \text{(McCormick LP relaxation)}
\end{aligned}
$$

and a brute force solves the fixed-$q$ LP for 2001 values of $q$ from 1 to 3.

`model.py` solves the model with SCIP (PySCIPOpt 6.3.0, spatial branch and bound) and also reads the published
MINLPLib file `haverly.lp` (downloaded at run time) into SCIP; SciPy 1.18.1 `linprog` solves the fixed-$q$ LPs, the
sequential LP and the relaxation, and SciPy SLSQP runs the local NLP from many starts.

## Run

```
bash run.sh            # prints what output.txt holds (downloads haverly.lp from MINLPLib into .cache/)
```

## Result

- SCIP global: objective -400.0000 (published primal bound -400), profit 400.0000; plan B=100, C->Y=100,
  pool->Y=100, q=1.000; gap 0.00e+00. The MINLPLib file gives the same objective.
- Restricted to q >= 2.5: profit 100.0000 (A=50, C->X=50, pool->X=50, q=3.000), a second valley.
- Sequential LP from 21 starts q0 = 1.0 to 3.0: only q0 = 1.0 reaches 400.00, and 9 starts stop at 0.00. SLSQP from
  200 random starts: `profit 400: 160, profit 100: 27, profit 0: 11, other or not converged: 2`.
- McCormick LP relaxation: profit bound 500.0000 against the optimum 400.0000.

## Checked by

The published MINLPLib numbers (primal bound -400), hand calculations of both plans (profit 400 and 100), the brute
force over 2001 fixed values of q (peaks at q = 1.000 with 400 and q = 3.000 with 100) and SLSQP agree with SCIP. The
McCormick bound -500 and ANTIGONE's published dual bound -600 are different valid relaxations and are not expected to
agree. See [VERIFY.md](VERIFY.md).

## More

- Summary (Korean): [../../summaries/23.md](../../summaries/23.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Follows [card 2](../02-blending/) (blending as an LP)
