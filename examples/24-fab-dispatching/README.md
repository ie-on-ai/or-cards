# Card 24: Wafer-fab dispatching at scale (SMT2020, PySCFabSim)

A fab has over a thousand tools and a lot passes hundreds of steps, returning to the same tool groups; whenever a
tool frees up, one of the lots waiting in front of it must go next, and the question is whether the rule for that
choice changes how many lots leave per day, how long they take and how much WIP piles up. The card runs three rules
(FIFO, CR, SPT) on the public SMT2020 dataset 1 fab in the PySCFabSim simulator, 5 seeds each, and compares the
results by paired differences.

## Model

This is a discrete-event simulation of a re-entrant queueing network, not an optimisation model: it answers "what
happens under this rule", not "which rule is best". The fab is SMT2020 dataset 1 (HVLM: 1043 tools, routes of 583
and 343 steps for part_3 and part_4, 57.20 lots released per day), simulated for 160 days from the dataset's
initial WIP and measured over days $T_0 = 80$ to $T_1 = 160$.

**Dispatching.** At tool $m$ and time $t$, the next lot is the lexicographically smallest key among the waiting lots
$Q_m(t)$. All three rules keep the simulator's first keys $\kappa_\ell$ (a lot that breaks the tool's minimum run goes
last, a lot under a queue-time limit goes first, then the setup time it causes, then priority) and change only the
rest:

$$
\begin{aligned}
\kappa_\ell(t) &= \left( b_{\ell m}, \ c_\ell, \ \sigma_{\ell m}, \ -\pi_\ell \right) && \text{(simulator keys, every rule)} \\
k_\ell^{\mathrm{FIFO}}(t) &= \left( \kappa_\ell(t), \ f_\ell, \ d_\ell \right) && \text{(FIFO)} \\
k_\ell^{\mathrm{CR}}(t) &= \left( \kappa_\ell(t), \ \mathrm{CR}_\ell(t) \right), \quad \mathrm{CR}_\ell(t) = \begin{cases} (d_\ell - t) / R_\ell & R_\ell \gt 0 \\ 1 & \text{otherwise} \end{cases}, \quad R_\ell = \sum_{j \in J_\ell(t)} \bar p_j && \text{(CR)} \\
k_\ell^{\mathrm{SPT}}(t) &= \left( \kappa_\ell(t), \ \bar p_{j_\ell(t)}, \ f_\ell, \ d_\ell \right) && \text{(SPT)} \\
\ell^{\ast}_m(t) &= \operatorname*{lexmin}_{\ell \in Q_m(t)} \ k_\ell^{\rho}(t) && \text{(next lot at tool } m \text{)}
\end{aligned}
$$

$f_\ell$ is when the lot started waiting at this step, $d_\ell$ its due date, $\bar p_j$ the mean processing time of
step $j$, $j_\ell(t)$ its current step and $J_\ell(t)$ the current and remaining steps. At batch tools the
simulator (`greedy.py`) groups the waiting lots by step and starts a batch only when it is full (maximum batch size).

**Metrics.** Lot $\ell$ is released at $r_\ell$ (negative for initial WIP), enters the window at
$s_\ell = \max(r_\ell, 0)$ and completes at $e_\ell$; $C$ is the set of lots completed in the window.

$$
\begin{aligned}
C &= \lbrace \ell : T_0 \le e_\ell \lt T_1 \rbrace, \quad TH = \frac{\lvert C \rvert}{T_1 - T_0} && \text{(throughput, lots per day)} \\
CT_p &= \frac{1}{\lvert C_p \rvert} \sum_{\ell \in C_p} (e_\ell - r_\ell), \quad C_p = \lbrace \ell \in C : \ell \text{ of part } p, \ r_\ell \ge 0 \rbrace && \text{(cycle time per part)} \\
WIP &= \frac{1}{T_1 - T_0} \sum_{\ell} \max\bigl( 0, \ \min(e_\ell, T_1) - \max(s_\ell, T_0) \bigr) && \text{(time-average WIP)} \\
\Delta N &= N(T_1) - N(T_0), \quad N(t) = \bigl\lvert \lbrace \ell : s_\ell \le t \lt e_\ell \rbrace \bigr\rvert && \text{(WIP rise)} \\
OT &= 100 \ \frac{\lvert \lbrace \ell \in C : e_\ell \le d_\ell \rbrace \rvert}{\lvert C \rvert} && \text{(on time, percent)} \\
g &= \frac{TH \cdot \overline{CT}}{WIP} - 1, \quad \overline{CT} = \frac{1}{\lvert C \rvert} \sum_{\ell \in C} (e_\ell - s_\ell) && \text{(gap to Little's law, } WIP = TH \cdot \overline{CT} \text{)}
\end{aligned}
$$

$g$ is computed from the means of $TH$, $\overline{CT}$ and $WIP$ over the 5 seeds.

**Verdict.** For each metric and seed $\omega$, $\delta_\omega = KPI^{\rho}_\omega - KPI^{\mathrm{FIFO}}_\omega$
(same seed); with the mean $\bar\delta$ and $h = t_{0.975, 4} \ s_\delta / \sqrt{5}$, a rule "differs" from FIFO only
when $\lvert \bar\delta \rvert \gt h$.

`model.py` downloads PySCFabSim (MIT) at a pinned commit and the SMT2020 data, checks both against pinned SHA-256
values, adds the SPT key without changing the simulator, and runs the 15 simulations in parallel processes; SciPy
1.18.1 gives the t quantiles.

## Run

```
bash run.sh            # prints what output.txt holds; downloads the simulator and the about 110 MB SMT2020 file into .cache/
unset VIRTUAL_ENV; uv run --python 3.12 --with-requirements requirements.txt python check.py   # independent checks, output in check_output.txt
```

## Result

- Throughput (lots/day): FIFO 51.55 +- 1.34, CR 56.30 +- 0.65, SPT 48.77 +- 1.78; the SMT2020 reference run 57.21.
- WIP rise over days 80-160: FIFO 452.20 +-107.36, CR 72.20 +-52.04, SPT 674.00 +-142.67 lots. CR - FIFO:
  throughput +4.75 +- 0.85 and WIP rise -380.00 +- 67.87, both "differs".
- SPT - FIFO differs on all six metrics, e.g. cycle time part_3 +9.24 +- 2.89 days and on time -28.49 +- 10.24.
- Little's law: TH x CT = 2187.8 vs WIP 2440.7 (-10.4 %) under FIFO, 2340.7 vs 2380.7 (-1.7 %) under CR,
  2328.7 vs 2757.4 (-15.5 %) under SPT; the reference run 2264.3 vs 2264.8.

## Checked by

Little's law holds for the reference run and nearly for CR (-1.7 %), and fails by 10.4 % and 15.5 % where WIP rises
(FIFO, SPT); flow balance confirms the accounting (releases minus completions per day = WIP rise per day, e.g. 5.648 against
5.653 under FIFO). One lot alone through each route matches a hand sum exactly (400.3409 h for part_4, 679.4486 h for
part_3), and a fresh replicate (seeds 5-9) repeats 10 of the 12 verdicts. See [VERIFY.md](VERIFY.md) and
`check_output.txt`.

## More

- Summary (Korean): [../../summaries/24.md](../../summaries/24.md)
- Follows [card 18](../18-wip-dispatching/) (WIP, cycle time and dispatching on one tool)
