# LP / MIP cards

Cards 1 to 4, with follow-ups 22 (after 1) and 23 (after 2).

Check pattern: a second solver on the exported model, a hand or brute-force solve of a small instance, and for LP the dual problem and the range of each shadow price.
Page links are the public card pages; folder links are the public example folders. Equations are copied from each folder's README.

## Card 1: Product mix under capacity

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-01/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/01-product-mix
- Shop-floor shape: Products share the hours of three machine groups and orders exceed capacity: which mix earns most, and what does one extra hour on the bottleneck group bring?

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- Hand solve of the 3 x 3 system with all groups full gives 20, 15, 15 (profit 2000).
- Re-solve with +1 hour on each group: the profit gains 10, 8, 4, equal to the shadow prices.
- Solve the dual LP: objective 2000 equals the primal profit (strong duality).
- Exported `.mps` in HiGHS, SciPy `linprog` and PuLP + HiGHS give the same plan, profit and prices. PuLP's 3.9999999999999996 is float noise of 4.
- Sign: SciPy returns marginals of the minimised (negated) problem, so flip the sign.

### Limits (from the card summary)

- The plan is non-degenerate, so the prices are unique; their validity range was not checked here (card 22 does it).
- Linear model: yields are assumed proportional, setups are not modelled.
- Three variables and three rows with made-up textbook numbers; it does not show real scale, data noise or demand ceilings.

## Card 22: Shadow-price validity ranges (HiGHS ranging), on the bumping-line kit

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-22/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/22-shadow-price-ranges
- Shop-floor shape: Follows card 1. How many hours a shadow price holds for, which tool group takes over beyond it, and whether the answer is the same on a panel line (synthetic bumping-line kit, 3 products, 13 tool groups).

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- Dual LP in SciPy: objective 2811.87 equals the primal, all 13 prices equal.
- Range ends by basis algebra in NumPy, equal to HiGHS ranging within 1e-6.
- Re-solve 0.01 inside and outside every range end: the slope inside equals the shadow price, outside it differs.
- A hand derivation in exact fractions for a reduced case (prices 73.01 and 24.37, ranges 21.19 .. 27.18 and 21.87 .. 47.20) agrees.

### Limits (from the card summary)

- Every number in the kit, the profit per lot and the orders is assumed; nothing was compared with a real line or company data.
- Ranges are for one value changing at a time, not two groups at once.
- At the exact range end the plan is degenerate and the solver's price is not determined; compare the slopes on both sides.
- The LP is an average-time plan: no process variability, breakdown moments, queues, q-times, partial batches or integer lots. A plan at 100 % utilisation cannot be kept in practice.
- The panel variant mixes sourced and assumed rules; the summary lists which. It is a comparison of tool-time structure, not a proposal to change process.

## Card 2: Blending / recipe ratios

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-02/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/02-blending
- Shop-floor shape: Raw materials are mixed into a 100 kg batch that must hold at least 40 % active content and at most 2.5 % impurity: the cheapest recipe, and what relaxing each spec would save.

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- Hand solve (impurity binds, C = 0): A = 37.5, B = 62.5, cost 387.5.
- Exact enumeration of all vertices, the exported `.mps` in HiGHS and SciPy agree on the kg, the cost and both prices.
- Re-solve with the impurity limit +0.1 kg: cost change -7.5, i.e. 75 per kg.
- Range check: the price 75 holds only for a small step. From 2.5 kg to 3.0 kg it holds; at 3.5 kg the plan changes to 50/50 and the cost change is -37.5, not -75.

### Limits (from the card summary)

- A shadow price is valid only over a range. Do not multiply it by a large step.
- At a degenerate vertex the dual values are not unique. The check at limit 3.0 kg returned a price of 0 for a binding row, so the example uses 2.5 kg. Compare slopes on both sides.
- Linear mixing rule only. Real chemistry can break the linear assumption.
- Three materials and two specs, made-up numbers; no quality scatter, stock or minimum charge.

## Card 23: Pooling (Haverly, SCIP)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-23/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/23-pooling
- Shop-floor shape: Follows card 2. Feeds go through a shared tank whose contaminant level depends on the day's mix, and each product has a limit: the rows become bilinear, so the problem is non-convex.

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- The published MINLPLib primal bound -400, hand calculations of both plans (profit 400 and 100) and SCIP agree.
- Brute force over 2001 fixed values of q (an LP each): peaks at q = 1.000 with 400 and q = 3.000 with 100.
- SciPy SLSQP from 200 random starts (seed 0) ends at profit 400, 100 or 0, which shows a local solver can stop at a worse plan.
- The McCormick bound -500 and ANTIGONE's published dual bound -600 are different valid relaxations and are not expected to agree.

### Limits (from the card summary)

- Twelve variables; shape only. Solve time at scale and large pooling instances were not tested.
- The sequential LP is a simple loop built for the card; Haverly's own recursion method was not read or reproduced.
- SLSQP stopping at 100 is evidence of a local optimum, not a proof. The q grid step is 0.001.
- A second global solver was not tested. The tank is assumed to mix as an average; no residence time or stock change.

## Card 3: Lot sizing with setups

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-03/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/03-lot-sizing
- Shop-floor shape: In which of 8 weeks to make one product, and how much, so that setup plus holding cost is least; also a variant with a capacity.

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- Wagner-Whitin dynamic programme (uncapacitated): 480, same plan in every variable as the MIP.
- Exported `.mps` in HiGHS and in SCIP, and PuLP + HiGHS and PuLP + SCIP_PY, all give 480.
- Capacitated variant: brute force over all 2^8 setup patterns gives 520. Several plans share that cost, so compare feasibility and cost, not plans.
- The naive rule (produce every week) costs 800, 66.7 % above the optimum. The LP relaxation bound is about 254 with the tight big-M and 25.0 with big-M = 1000, against the true 480, which shows why the bound quality matters.

### Limits (from the card summary)

- Eight weeks and one product. The run is under a second and closes at gap 0, so it does not show how the time limit and gap behave on larger models.
- Wagner-Whitin works for one product without capacity only. The 2^T brute force becomes too slow to run as T grows.
- Setup cost only: no setup time, no sequence dependence, no shared resource across products.
- A MIP's solve time cannot be predicted from its size; keep the solver time limit.

## Card 4: Job-shop / flow-shop scheduling

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-04/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/04-job-shop
- Shop-floor shape: Orders visit machines in their own order with a maintenance window: the schedule with the earliest finish of all work (makespan), on ft06 (6 x 6) and a 4 x 3 toy.

### Model (from the folder README)

Job $j$ has operations $k = 1, \dots, n_j$ in a fixed order; operation $(j, k)$ needs machine $\mu_{jk}$ for
$d_{jk}$ hours. Decision variables: start times $s_{jk}$ and the makespan $C_{\max}$.

$$
\begin{aligned}
\min\quad & C_{\max} && \text{(makespan)} \\
\text{s.t.}\quad & C_{\max} = \max_{j} \left( s_{j, n_j} + d_{j, n_j} \right) && \text{(makespan)} \\
& s_{j,k} \ge s_{j,k-1} + d_{j,k-1} && \forall j,\ k = 2, \dots, n_j \quad \text{(precedence)} \\
& s_{jk} + d_{jk} \le s_{j'k'} \ \lor \ s_{j'k'} + d_{j'k'} \le s_{jk} && \forall (j,k) \ne (j',k') \text{ with } \mu_{jk} = \mu_{j'k'} \quad \text{(no overlap)} \\
& s_{jk} + d_{jk} \le a \ \lor \ s_{jk} \ge a + \ell && \forall (j,k) \text{ with } \mu_{jk} = m_0 \quad \text{(maintenance)} \\
& s_{jk} \in \lbrace 0, \dots, T \rbrace, \quad C_{\max} \in \lbrace 0, \dots, T \rbrace && \forall j, k \quad \text{(domains)}
\end{aligned}
$$

Maintenance (toy only): machine $m_0 = 1$ is down from $a = 4$ for $\ell = 3$ hours, i.e. during $[4, 7)$. The
horizon $T$ is the sum of all operation times, plus $\ell$ when there is a window. All times are integers.

`model.py` solves this with OR-Tools CP-SAT 9.15.6755: each operation is an interval variable, every machine gets
`add_no_overlap` (the maintenance block is a fixed interval on machine 1), and `add_max_equality` sets $C_{\max}$;
8 workers, limits 60 s and 4000 MB.

### Check pattern (from VERIFY.md)

- ft06 gives 55, equal to the lower bound and best known value in Weise's jsspInstancesAndResults table.
- An independent checker recomputes each schedule (job order, no machine overlap, the maintenance window) and gets 55, 12 and 15.
- Toy 4 x 3: brute force over all (4!)^3 = 13 824 machine-order combinations (1 860 deadlock-free) gives 12 without maintenance and 15 with machine 1 down during [4, 7).

### Limits (from the card summary)

- ft06 is an easy instance (0.01 s), so it says nothing about speed on large ones. That large ones need heuristics or decomposition was not tested.
- The brute force is a check for tiny instances only.
- No re-entrant flow, setups or batches; only makespan, no lateness; one fixed maintenance window, not unpredictable breakdowns.
