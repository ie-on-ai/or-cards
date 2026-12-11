# Stochastic cards

Card 21, with follow-up 25 (after 21).

Check pattern: a closed form or hand calculation plus simulation with intervals; for the MDP, value-iteration bounds and a second exact method.
Page links are the public card pages; folder links are the public example folders. Equations are copied from each folder's README.

## Card 21: Maintenance and renewal

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-21/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/21-maintenance-renewal
- Shop-floor shape: A tool wears and one day fails: replace after failure (costly) or at a planned age (cheaper, but gives up remaining life)? Weekly condition as a Markov chain, long-run cost per week.

### Model (from the folder README)

Weekly condition states 1 good, 2 fair, 3 poor, 4 bad, and F failed (absorbing: a failure ends the tool's life).
Assumed transition matrix $P$ (rows: this week, columns: next week):

| | 1 | 2 | 3 | 4 | F |
|---|---:|---:|---:|---:|---:|
| 1 | 0.80 | 0.15 | 0 | 0 | 0.05 |
| 2 | 0 | 0.70 | 0.20 | 0 | 0.10 |
| 3 | 0 | 0 | 0.65 | 0.25 | 0.10 |
| 4 | 0 | 0 | 0 | 0.60 | 0.40 |
| F | 0 | 0 | 0 | 0 | 1 |

$Q$ is $P$ restricted to the four working states, $L$ the life from state 1, $e_1$ the unit vector of state 1;
replacement after a failure costs $C_f = 100$, a planned replacement $C_p = 20$.

$$
\begin{aligned}
t_i &= 1 + \sum_{j=1}^{4} Q_{ij} t_j \quad \forall i = 1, \dots, 4 && \text{(expected weeks to failure: } (I - Q) t = \mathbf{1} \text{)} \\
a_k &= \mathbb{P}(L \gt k) = \sum_{i=1}^{4} \left( e_1^{\top} P^{k} \right)_i && \text{(survival after } k \text{ weeks)} \\
\rho_{\mathrm{RTF}} &= \frac{C_f}{t_1} && \text{(run to failure, cost per week)} \\
\rho(n) &= \frac{C_p a_n + C_f (1 - a_n)}{\sum_{k=0}^{n-1} a_k}, \quad n = 1, \dots, 40 && \text{(replace at age } n \text{)} \\
n^{\ast} &= \arg\min_{1 \le n \le 40} \rho(n) && \text{(best interval)}
\end{aligned}
$$

Both rates are renewal-reward ratios: expected cost of one cycle over its expected length
($\sum_{k \lt n} a_k = \mathbb{E}[\min(L, n)]$).

No optimisation solver is called: `model.py` solves the 4 x 4 linear system with NumPy and evaluates $\rho(n)$ for
every $n$; simulations serve as checks.

### Check pattern (from VERIFY.md)

- Hand back-substitution (t4 = 1/0.4 = 2.5, t3 = (1 + 0.25 x 2.5)/0.35 = 4.6429), 200000 simulated lives and 10 simulations of 100000 weeks per policy (run to failure 10.1804 +- 0.0336, age 8: 9.1807 +- 0.0629) agree with the formulas.

### Limits (from the card summary)

- Only two policies (run to failure, replace at 8 weeks) were simulated; the 4- and 12-week values rest on the formulas alone.
- Replacement is instant. The policy uses age only, not observed condition; a condition-based rule may cost less but was not built.
- Transition probabilities and costs are assumed; estimating them from failure history, and the error of that estimate, are not covered. One tool only.

## Card 25: Plating-tool PM timing with the descum q-time (MDP, value iteration)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-25/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/25-plating-maintenance-qtime
- Shop-floor shape: Follows card 21. When to stop plating for the 4-hour anode and filter change, within the allowed 300 wafers early, so that the most lots are plated and the fewest re-descummed (method of Geurtsen, Adan and Atan 2022, on the synthetic bumping-line kit).

### Model (from the folder README)

One step is the mean plating time per lot (60 min). From the kit: PM every $P = 60$ lots, up to $F = 12$ lots early,
lasting $D = 4$ steps; q-time $Q = 8$ steps; zone cap $B = 6$ lots. Descum (M1) and plating (M2) are each up or
down, $a_1, a_2 \in \lbrace \mathrm{up}, \mathrm{down} \rbrace$; an up or down state ends within one step with
probability $1 - e^{-1/\text{mean}}$ (means in steps: descum MTBF 40 h, MTTR 2 h; plating 50 h, 3 h). A production
state is $s = (n, x, a_1, a_2)$: lots left to the PM limit, lots in the zone, and the two machine states. A PM state is
$(r, n, x, a_1)$ with $r$ the PM steps left; it has no plating state, since plating is in the PM. Actions: continue
($C$) or start the PM now. Outside a PM, one step does

$$
\begin{aligned}
m_2 &= \mathbf{1}[a_2 = \mathrm{up}] \ \mathbf{1}[x \gt 0 \lor a_1 = \mathrm{up}] && \text{(plating takes a lot)} \\
m_1 &= \mathbf{1}[a_1 = \mathrm{up}] \ \mathbf{1}[x \lt B \lor m_2 = 1] && \text{(descum makes a lot)} \\
x' &= x + m_1 - m_2, \quad n' = n - m_2 && \text{(zone and lots to the limit)}
\end{aligned}
$$

During a PM plating takes nothing for $D$ steps (a plating stop under way is absorbed into it), descum keeps filling
the zone up to $B$, and plating restarts as up. The next limit stays where it was planned. The MDP:

$$
\begin{aligned}
\mathrm{late}(x) &= x \cdot \mathbf{1}[x + D \gt Q] && \text{(lots that expire at a PM start)} \\
r(s, C) &= m_2, \quad r(s, \mathrm{PM}) = -W \ \mathrm{late}(x), \quad n' = n + P && \text{(reward; next limit as planned)} \\
A(s) &= \begin{cases} \lbrace C, \mathrm{PM} \rbrace & 1 \le n \le F \\ \lbrace \mathrm{PM} \rbrace & n = 0 \\ \lbrace C \rbrace & \text{otherwise} \end{cases} && \text{(actions)} \\
g + h(s) &= \max_{a \in A(s)} \Bigl\lbrace r(s, a) + \sum_{s'} P_a(s, s') \ h(s') \Bigr\rbrace \quad \forall s && \text{(Bellman, long-run average reward)} \\
V_{k+1}(s) &= \max_{a \in A(s)} \Bigl\lbrace r(s, a) + \sum_{s'} P_a(s, s') \ V_k(s') \Bigr\rbrace \quad \forall s && \text{(value iteration)} \\
\underline{g}_k &= \min_s \left( V_{k+1} - V_k \right), \quad \overline{g}_k = \max_s \left( V_{k+1} - V_k \right), \quad \text{stop when } \overline{g}_k - \underline{g}_k \le \varepsilon \ \underline{g}_k && \text{(bounds on } g \text{)}
\end{aligned}
$$

A PM started with $x$ lots in the zone makes each of them wait at least $x + D$ steps, so $\mathrm{late}(x)$ is a
lower bound on the re-descummed lots; each costs $W$ lots of output ($W = 1$ main, $W = 0$ the paper's objective,
$W = 5$ assumed); $\varepsilon = 10^{-4}$. A policy $\sigma$ is evaluated exactly from its stationary distribution,
$\pi^{\top} P_\sigma = \pi^{\top}$, $\mathbf{1}^{\top} \pi = 1$, $g_\sigma = \pi^{\top} r_\sigma$.

`model.py` builds the sparse transition matrices with NumPy and SciPy and runs Tijms' value iteration (the paper's
Algorithm 1) itself; Howard's policy iteration, the LP over state-action frequencies in HiGHS 1.16.0 and a Monte Carlo
with its own step code are the checks.

### Check pattern (from VERIFY.md)

- Value iteration with bounds on the long-run average reward: stop when upper minus lower bound is within epsilon (1e-4) of the lower bound.
- Howard's policy iteration and the LP over state-action frequencies in HiGHS give the same optimum inside the value-iteration bounds for W = 1, 0 and 5 (W = 1: 0.847069, the same action in every visited state).
- A Monte Carlo with lot ages and its own step code matches the exact figures within its 95 % intervals (W = 1: 21.153 +- 0.008 lots/day), and shows that the MDP's late-lot term misses about half of all re-descum.
- The paper's Table 2 is reproduced only in part.

### Limits (from the card summary)

- Every number in the kit is assumed, and nothing was compared with a real line or company data.
- The two machines run at equal speed as in the paper; the effect of a faster descum was not tested.
- The q-time term is a lower bound (only lots in the zone at the PM start). W = 1 and 5 are assumptions, and the W = 5 policy was not run in Monte Carlo.
- Exponential times and 60-minute steps make the model's mean stops longer than the kit's (descum 2.54 h, plating 3.53 h against 2 h and 3 h).
- The method reproduction rests on choices the card made where the paper is silent, so it does not claim to reproduce Table 2 exactly. The paper's reinforcement learning and real-line results (Table 3) were not built.
