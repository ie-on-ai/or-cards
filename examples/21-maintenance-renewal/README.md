# Card 21: Maintenance and renewal

A tool wears with use and one day stops: replacing it after a failure costs lost output and urgent repair, while a
planned replacement costs less but gives up the remaining useful life. The card models the weekly condition as a Markov chain
and compares running to failure with replacing at a fixed age, by long-run cost per week.

## Model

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

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- Expected weeks to failure from states 1 to 4: `[9.8214 6.4286 4.6429 2.5   ]`; 200000 simulated lives:
  9.8300 +- 0.0283.
- Run to failure: 10.1818 per week. Replace at 4, 8, 12 weeks: 10.2735, 9.1695, 9.4775.
- Best interval n=8 weeks: 9.1695 per week, 9.9% below run-to-failure.

## Checked by

Hand back-substitution (t4 = 1/0.4 = 2.5, t3 = (1 + 0.25 x 2.5)/0.35 = 4.6429), the 200000 simulated lives, and 10
simulations of 100000 weeks per policy (run to failure 10.1804 +- 0.0336, age 8: 9.1807 +- 0.0629) agree with the
formulas. Only these two intervals were simulated; the policy is age-based and ignores the observed condition. See
[VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/21-maintenance-renewal/demo.py/wasm)
- Summary (Korean): [../../summaries/21.md](../../summaries/21.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
- Followed by [card 25](../25-plating-maintenance-qtime/) (plating-tool PM timing with a q-time, MDP)
