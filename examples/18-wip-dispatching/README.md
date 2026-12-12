# Card 18: WIP, cycle time and dispatching

WIP piles up in front of one tool and cycle time grows, sharply as utilisation nears 100 %; the decisions are how
busy to run the tool and in which order to pick the waiting jobs. The card simulates an M/M/1 queue at utilisation
0.5, 0.8 and 0.95, checks it against the closed forms and Little's law, and compares first-in first-out (FIFO) with
shortest-job-first (SJF) on the same arrivals and job sizes.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- rho = 0.5: FIFO Wq 0.503+-0.007 (theory 0.500), L 1.005+-0.009 (theory 1.000), Little lam*(Wq+1/mu) = 1.003;
  SJF Wq 0.358+-0.004 (theory 0.356).
- rho = 0.8: FIFO Wq 3.152+-0.076 (theory 3.200), L 3.948+-0.082 (theory 4.000), Little 3.952; SJF Wq 1.486+-0.021
  (theory 1.506).
- rho = 0.95: FIFO Wq 18.737+-2.202 (theory 18.050), L 19.714+-2.244 (theory 19.000), Little 19.687; SJF Wq
  5.085+-0.394 (theory 5.001).
- FIFO minus SJF, paired on the same jobs: 0.144+-0.004, 1.666+-0.056, 13.652+-1.812 hours of mean wait.

## Checked by

All closed-form values and the Phipps/Schrage SJF values lie inside the 95 % intervals, and L (counted over time) and
lam*W (counted per job) agree within 0.03. SJF cuts the mean wait by 29 %, 53 % and 73 %, but long jobs wait longer
and can starve (not simulated here), which the mean hides; at rho = 0.95 the interval is wide. See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/18-wip-dispatching/demo.py/wasm)
- Summary (Korean): [../../summaries/18.md](../../summaries/18.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by [card 24](../24-fab-dispatching/) (dispatching in a whole wafer fab)
