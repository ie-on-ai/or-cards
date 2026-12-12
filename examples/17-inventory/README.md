# Card 17: Inventory and safety stock

A season's volume must be made before demand is known, and a line that reviews stock every period pays a fixed cost
per order: in both cases the question is how much to make or order, and when. The card solves (A) a one-season
newsvendor in closed form and (B) a 6-period periodic-review inventory problem by dynamic programming, whose optimal
policy turns out to be an (s, S) rule.

## Model

**A. Newsvendor.** Demand $D \sim N(\mu, \sigma^2)$ with $\mu = 100$, $\sigma = 20$; unit cost $c = 4$, price
$p = 10$, salvage $v = 1$. The decision is the quantity $Q$.

$$
\begin{aligned}
\max_{Q \ge 0} \ \mathbb{E}[\Pi(Q)] &= p \ \mathbb{E}[\min(D, Q)] + v \ \mathbb{E}[(Q - D)^{+}] - c Q && \text{(expected profit)} \\
F(Q^{\ast}) &= \frac{p - c}{(p - c) + (c - v)} = \mathrm{CR} && \text{(critical ratio)} \\
Q^{\ast} &= \mu + \sigma \ \Phi^{-1}(\mathrm{CR}) && \text{(closed form)}
\end{aligned}
$$

**B. Periodic review with a fixed order cost.** Periods $t = 1, \dots, 6$; $x$ is the inventory position at the start
of a period (negative = backlog), $y \ge x$ the position after ordering (decision). Demand per period $\pi_d$ is
Poisson(5), cut at $d_{\max} = 25$ with the remaining mass added to the last value; fixed cost $K = 20$, unit cost
$c_u = 2$, holding $h = 1$, backlog $b = 5$ per unit and period; positions are clipped to the grid $[-40, 40]$.

$$
\begin{aligned}
V_{7}(x) &= 0 && \text{(terminal value)} \\
V_t(x) &= \min_{y \in \lbrace x, \dots, 40 \rbrace} \Bigl\lbrace K \ \mathbf{1}[y \gt x] + c_u (y - x) + G_t(y) \Bigr\rbrace && \text{(Bellman)} \\
G_t(y) &= \sum_{d=0}^{d_{\max}} \pi_d \Bigl[ h (y - d)^{+} + b (d - y)^{+} + V_{t+1}\bigl( \mathrm{clip}(y - d) \bigr) \Bigr] && \text{(expected cost after ordering)}
\end{aligned}
$$

The policy found is read as "order up to $S_t$ when $x \le s_t$, otherwise do not order".

No optimisation solver is called: `model.py` uses SciPy 1.18.1 (`norm.ppf` for the closed form, `quad` for the
expected profit), 10^6 NumPy Monte Carlo draws, and a hand-written backward DP.

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- A: `CR=0.6667  Q*=108.615`; expected profit at Q* 534.552 by integration, 534.545 +- 0.255 by Monte Carlo; best
  integer Q = 109 by both.
- B: expected total cost from stock 0 = 144.667; simulated 144.692 +- 0.088.
- B policies: period 1 s=2, S=15; period 4 s=3, S=13; period 6 s=-4, S=5; the policy is (s,S) in every one of the
  6 periods.

## Checked by

A brute force over integer Q from 0 to 200 (by integration and by 10^6 Monte Carlo draws) gives 109, the integer next
to the closed-form 108.615; 200000 simulated 6-period runs of the DP policy give 144.692 +- 0.088 against the DP's
144.667. The simulation reuses the DP's own policy and demand model, so it checks the arithmetic, not the
assumptions. See [VERIFY.md](VERIFY.md).

## More

- Interactive marimo demo (KO/EN, runs in browser WASM via `molab` or locally with `uvx marimo run --sandbox demo.py`):
  [demo.py](demo.py) · [Open in molab (WASM)](https://molab.marimo.io/github/ie-on-ai/or-cards/blob/main/examples/17-inventory/demo.py/wasm)
- Summary (Korean): [../../summaries/17.md](../../summaries/17.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
