# Card 25: Plating-tool PM timing with the descum q-time (MDP, value iteration; method of Geurtsen, Adan and Atan 2022), on the bumping-line kit

The bump-plating tool's anode and filter must be changed every 1500 wafers (up to 300 wafers early) and the change
stops plating for 4 hours, while a lot that leaves descum must start plating within 8 hours or be re-descummed, and
descum is held once 6 lots wait: within the allowed window, when should plating stop so that the most lots are
plated and the fewest re-descummed? The card models descum, the q-time zone and plating on the shared synthetic kit
as a Markov decision process, solves it by value iteration, and compares the optimal policy with simple rules.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds (reads ../../kits/bumping-line/line.json)
```

## Result

- 2590 states; value iteration (W = 1) stops after 5894 iterations with bounds `[0.847027, 0.847111]`.
- Policy with W = 1, in the window: start the PM whenever plating is down and descum up (`U-D 1~12: always`), never
  while both run (`U-U 1~12: never`); the output's panel labels name descum first, then plating (U up, D down).
- Per day, exact: PM at the limit 20.912 lots and 0.952 late lots; "window, zone <= 4" 20.935 (+0.112 %) and 0.806;
  value iteration W = 1 21.150 (+1.141 %) and 0.820; no PM at all (upper bound) 21.894.
- The paper's toy grid (method check, W = 0): 864 instances (paper: 863), throughput gain mean 1.661 % against the
  paper's 1.129 %.

## Checked by

Policy iteration and the HiGHS LP give the same optimum inside the value-iteration bounds for W = 1, 0 and 5 (W = 1:
0.847069, the same action in every visited state); a Monte Carlo with lot ages and its own step code matches the exact
figures within its 95 % intervals (W = 1: 21.153 +- 0.008 lots/day) and shows that the MDP's late-lot term misses
about half of all re-descum. The paper's Table 2 is reproduced only in part. See [VERIFY.md](VERIFY.md).

## More

- Summary (Korean): [../../summaries/25.md](../../summaries/25.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Kit: [../../kits/bumping-line/](../../kits/bumping-line/)
- Follows [card 21](../21-maintenance-renewal/) (maintenance and renewal, Markov chain)
