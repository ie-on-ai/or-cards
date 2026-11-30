# Queueing and simulation cards

Cards 18 and 19, with follow-up 24 (after 18). Card 26 (buffer sizing on a back-end line, after 19) is being rebuilt and has no page or example yet; name it as being rebuilt, with no link.

Check pattern: several seeds or replications with 95 % confidence intervals, compared with a closed form, Little's law or an exact solution.
Page links are the public card pages; folder links are the public example folders. Equations are copied from each folder's README.

## Card 18: WIP, cycle time and dispatching

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-18/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/18-wip-dispatching
- Shop-floor shape: WIP piles up in front of one tool and cycle time grows sharply as utilisation nears 100 %: how busy to run the tool, and in which order to pick waiting jobs (FIFO versus SJF).

### Model (from the folder README)

This is a queueing simulation, not an optimisation model: it answers "what happens", not "what is best". Job $k$
arrives at $t_k$ and needs $s_k$ hours; $\mathrm{Exp}(\lambda)$ has mean $1/\lambda$. With $\lambda = 1$ job/h and
$\mu = 1/\rho$, the simulation computes

$$
\begin{aligned}
t_k &= t_{k-1} + a_k, \quad a_k \sim \mathrm{Exp}(\lambda), \quad s_k \sim \mathrm{Exp}(\mu) && \text{(arrivals and job sizes)} \\
b_k &= \max(t_k, e_{k-1}), \quad e_k = b_k + s_k && \text{(FIFO start and end)} \\
\text{next job at time } \tau &= \arg\min_{k \in Q(\tau)} s_k && \text{(SJF, non-preemptive)} \\
\hat W_q &= \frac{1}{\lvert K \rvert} \sum_{k \in K} (b_k - t_k), \quad K = \lbrace k : t_k \ge T_0, \ b_k \le T \rbrace && \text{(sampled wait)} \\
\hat L &= \frac{1}{T - T_0} \int_{T_0}^{T} N(t) \ dt && \text{(time-average jobs in system)}
\end{aligned}
$$

where $Q(\tau)$ are the jobs waiting when the tool frees up at $\tau$ and $N(t)$ counts jobs in queue and in service.
A wait is recorded only when service starts before the horizon $T$, so jobs still waiting at $T$ are dropped (a tiny
downward bias). The results are compared with

$$
\begin{aligned}
\rho &= \frac{\lambda}{\mu}, \quad W_q = \frac{\rho}{\mu - \lambda}, \quad L = \frac{\rho}{1 - \rho} && \text{(M/M/1 closed forms, FIFO)} \\
L &= \lambda W, \quad W = W_q + \frac{1}{\mu} && \text{(Little's law)} \\
W_q^{\mathrm{SJF}} &= \int_0^\infty \frac{\lambda E[S^2] / 2}{\bigl( 1 - \rho(x) \bigr)^2} \ \mu e^{-\mu x} \ dx, \quad \rho(x) = \lambda \Bigl( \frac{1}{\mu} - \Bigl( x + \frac{1}{\mu} \Bigr) e^{-\mu x} \Bigr) && \text{(Phipps/Schrage)}
\end{aligned}
$$

with $E[S^2] = 2/\mu^2$. Each load runs $R$ = 20 replications of $T$ = 50,000 h, discarding the first
$T_0$ = 5,000 h; results are the mean and the 95 % t-interval half-width over the replications.

`model.py` simulates with SimPy 4.1.2 (`PriorityResource`: equal priority for FIFO, the job size as priority for SJF)
and integrates the SJF formula with SciPy 1.18.1 `quad`.

### Check pattern (from VERIFY.md)

- M/M/1 simulation at utilisation 0.5, 0.8 and 0.95, R = 20 replications of T = 50,000 h, warm-up 5,000 h discarded; report the mean and the 95 % t-interval half-width.
- All closed-form values and the Phipps/Schrage SJF values lie inside the 95 % intervals; L (counted over time) and lambda x W (counted per job) agree within 0.03.
- SJF cuts the mean wait by 29 %, 53 % and 73 %, but the mean hides that long jobs wait longer and can starve.

### Limits (from the card summary)

- Only the mean wait was reported: no tail, and starvation was not simulated.
- SJF needs the job size in advance. Sizes are assumed exponential and the gain depends on their spread.
- At utilisation 0.95 the interval is wide (half-width about 12 % of the mean), so it needs longer and more replications.
- Jobs still waiting at the end are dropped, a tiny downward bias. One tool only: no line of several tools, breakdowns or re-entry.

## Card 19: Simulation + optimization

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-19/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/19-sim-opt-buffer
- Shop-floor shape: Between two process steps sits a buffer: the smallest buffer B that reaches a target throughput of 0.90 jobs per time unit, found by simulating each candidate from 1 to 8.

### Model (from the folder README)

Two machines in series with a buffer of $B$ jobs between them. Machine 1 never starves and blocks while the buffer
holds $B$ jobs; machine 2 starves when the buffer is empty and is never blocked. Service times are exponential with
means $m_1 = 0.9$ and $m_2 = 1.0$.

$$
\begin{aligned}
\min_{B \in \lbrace 1, \dots, 8 \rbrace} \ & B \quad \text{s.t.} \quad \theta(B) \ge \theta^{\mathrm{target}} = 0.90 && \text{(smallest buffer)} \\
\hat\theta_r(B) &= \frac{N_r(B)}{H - W}, \quad r = 1, \dots, R && \text{(one simulated run)} \\
\hat B &= \min \bigl\lbrace B : \bar\theta(B) \ge \theta^{\mathrm{target}} \bigr\rbrace && \text{(choice from the simulated means)} \\
\pi_k &= \frac{\rho^{k}}{\sum_{j=0}^{B+2} \rho^{j}}, \quad \rho = \frac{m_2}{m_1}, \quad k = 0, \dots, B + 2 && \text{(exact: birth-death chain)} \\
\theta(B) &= \frac{1}{m_2} \left( 1 - \pi_0 \right) && \text{(exact throughput)}
\end{aligned}
$$

$N_r(B)$ is the number of jobs machine 2 completes after the warm-up $W = 500$ up to $H = 5000$; $\bar\theta(B)$ is
the mean over $R = 30$ replications, with a 95 % half-width $2.045 \ s / \sqrt{R}$. State $k$ of the exact chain counts
the jobs in the buffer, in machine 2 and blocked at machine 1 ($B + 3$ states); it holds only for exponential times.

`model.py` simulates with SimPy 4.1.2 (a `Store` of capacity $B$ between two processes) and computes the exact value
by the closed form and, as a second route, from the global balance equations with NumPy.

### Check pattern (from VERIFY.md)

- Compare every simulated mean for B = 1 to 8 with the exact birth-death solution (closed form, and from the global balance equations in NumPy), with a 95 % interval over R = 30 replications. All lie inside; the largest gap is 0.0038 at B = 7.
- An independent long run confirms B = 5.
- The objective is noisy: in the first screen the interval for B = 4 contains 0.90 although the true value is 0.8981, so a rule on one noisy mean can pick 4 or 5 depending on the seed.

### Limits (from the card summary)

- Exponential work times are assumed, and the exact answer depends on it.
- Two machines only; no breakdowns, setups or several items.
- The first selection rule (smallest B whose mean passes) is weak against noise. The card used a longer final run and a rule on the lower end of the interval; it did not use common random numbers.
- B = 0 was not evaluated (SimPy `Store` does not allow capacity 0). All 8 candidates were enumerated; many candidates or variables need a search algorithm the card does not show.

## Card 24: Wafer-fab dispatching at scale (SMT2020, PySCFabSim)

- Card page: https://ie-on-ai.github.io/en/guides/which-or-problem/card-24/
- Example folder: https://github.com/ie-on-ai/or-cards/tree/main/examples/24-fab-dispatching
- Shop-floor shape: Follows card 18. A fab with over a thousand tools and re-entrant routes: does the rule for choosing the next lot (FIFO, CR, SPT) change throughput, cycle time and WIP? Public SMT2020 dataset 1 in the PySCFabSim simulator, 5 seeds each.

### Model (from the folder README)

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

### Check pattern (from VERIFY.md)

- Compare rules by paired differences per seed: a rule differs from FIFO only when |mean difference| is larger than the 95 % t half-width (4 degrees of freedom).
- Little's law holds for the reference run and nearly for CR (-1.7 %), and fails by 10.4 % and 15.5 % where WIP rises (FIFO, SPT). Flow balance confirms the accounting (5.648 against 5.653 under FIFO).
- One lot alone through each route matches a hand sum exactly (400.3409 h for part_4, 679.4486 h for part_3).
- A fresh replicate (seeds 5-9) repeats 10 of the 12 verdicts.

### Limits (from the card summary)

- The result is for "the SMT2020 fab as run in PySCFabSim", not the fab itself: FIFO throughput is 9.9 % below the reference run, and the summary lists behaviour differences whose effects were not measured.
- Shortened horizon (160 days, 80 measured); FIFO and SPT did not reach steady state.
- Five seeds per rule; wide intervals (for example CR on-time rate +-26.31 points) need more seeds. The same seed does not give the rules the same breakdowns.
- Three rules only. The measurement window was chosen after a seed-0 run; metrics and verdict rule were fixed before the 15 runs.
- That litho is the bottleneck is an estimate from one seed. Data terms of use are not stated (terms not stated); the data is downloaded at run time, not stored.
