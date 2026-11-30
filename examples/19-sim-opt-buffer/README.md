# Card 19: Simulation + optimization

Between two process steps sits a buffer for WIP; work times vary, so the second machine starves or the first one
blocks, and a bigger buffer raises output but also WIP and floor space. The card finds the smallest buffer B that
reaches a target throughput of 0.90 jobs per time unit by simulating every candidate from 1 to 8, and checks the
choice against the exact birth-death solution.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- `B=4: simulated 0.8977 +- 0.0041   exact 0.8981`; `B=5: simulated 0.9176 +- 0.0045   exact 0.9160`.
- Chosen B (smallest estimate >= target) = 5.
- Longer runs with fresh seeds: B=4 0.8982 +- 0.0012 (does NOT clearly reach 0.9), B=5 0.9163 +- 0.0010 (reaches).

## Checked by

Every simulated mean for B = 1 to 8 lies inside its 95 % interval around the exact value (largest gap 0.0038 at B = 7),
and the independent long run confirms B = 5. The objective is noisy: in the first screen the interval for B = 4
contains 0.90 although the true value is 0.8981, so a rule on one noisy mean can pick 4 or 5 depending on the seed.
See [VERIFY.md](VERIFY.md).

## More

- Summary (Korean): [../../summaries/19.md](../../summaries/19.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by card 26 (being rebuilt; not in the public release yet)
