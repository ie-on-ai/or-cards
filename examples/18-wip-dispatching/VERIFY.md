# Verify card 18: M/M/1 queue and dispatching (SimPy 4.1.2, Python 3.12.12, numpy 2.5.4, scipy 1.18.1)

Setup: lam = 1 job/hour, mu = 1/rho, 20 replications per utilisation, 50,000 h each, first 5,000 h discarded.
Independent methods: closed-form M/M/1 formulas, Little's law (L = lam*W, computed from the simulated Wq), and for
SJF the Phipps/Schrage non-preemptive M/G/1 formula integrated numerically with scipy.
Wall time: 44.8 s for everything (output.txt). Values are mean +- 95 % t-interval over the 20 replications.

| rho | Wq sim | Wq theory | L sim (time-average) | L theory | Little lam*(Wq+1/mu) |
|---|---|---|---|---|---|
| 0.50 | 0.503 +- 0.007 | 0.500 | 1.005 +- 0.009 | 1.000 | 1.003 |
| 0.80 | 3.152 +- 0.076 | 3.200 | 3.948 +- 0.082 | 4.000 | 3.952 |
| 0.95 | 18.737 +- 2.202 | 18.050 | 19.714 +- 2.244 | 19.000 | 19.687 |

All six theory values lie inside the 95 % intervals. L (counted over time) and lam*W (counted per job) agree
within 0.03: Little's law holds in the run.

FIFO vs SJF on identical arrivals and job sizes (paired differences):

| rho | FIFO Wq | SJF Wq sim | SJF Wq theory | FIFO minus SJF |
|---|---|---|---|---|
| 0.50 | 0.503 | 0.358 +- 0.004 | 0.356 | 0.144 +- 0.004 |
| 0.80 | 3.152 | 1.486 +- 0.021 | 1.506 | 1.666 +- 0.056 |
| 0.95 | 18.737 | 5.085 +- 0.394 | 5.001 | 13.652 +- 1.812 |

SJF theory is inside the interval at 0.5 and 0.95; at 0.8 it is 0.020 above the sim, 0.96 half-widths (inside).
Result: PASS. SJF cuts mean wait by 29 %, 53 %, 73 % at the three loads. The catch (not simulated here): long jobs
wait longer under SJF and can starve; the mean hides it. Mean wait only: the example does not report the tail.
Caveats: rho = 0.95 has a wide interval (about +-12 %): near full load, more or longer runs are needed.
Waiting time is measured for jobs that arrived after warm-up; the last jobs still waiting at 50,000 h are
dropped (a tiny downward bias). Exponential job sizes assumed; the SJF gain depends on size variability.
