# Verify card 17: inventory (numpy 2.5.4, scipy 1.18.1, Python 3.12.12). Wall time 1.7 s (last run).
Data: synthetic (demand N(100,20), cost 4, price 10, salvage 1; Poisson(5) demand, K=20, c=2, h=1, b=5).

## Part A newsvendor: PASS
| method | result |
|---|---|
| closed form, Q* = mu + sd*z(Cu/(Cu+Co)), CR = 6/9 | Q* = 108.615 |
| brute force over integer Q 0..200 (profit by numerical integration) | best Q = 109 |
| brute force over Q 0..200 with 10^6 Monte Carlo draws | best Q = 109 |
| expected profit at Q*: integral / Monte Carlo | 534.552 / 534.545 +- 0.255 |
The continuous optimum 108.615 rounds to the integer optimum 109 (profit is flat near the top).

## Part B finite-horizon DP, 6 periods: PASS
Backward DP over inventory -40..40, orders up to 40. Structural check (asserted in code for all 6 periods, model.py L79-86; output.txt L17 shows it passing): the optimal action is an (s,S) rule.
| quantity | DP | simulation of the DP policy (200000 runs) |
|---|---|---|
| expected total cost from stock 0 | 144.667 | 144.692 +- 0.088 |
Policies found: period 1 s=2, S=15; period 4 s=3, S=13; period 6 s=-4, S=5.
Limits: the simulation reuses the DP's own policy and demand model, so it checks the arithmetic of the DP, not the model assumptions.
