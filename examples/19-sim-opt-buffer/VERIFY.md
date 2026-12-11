# Verify card 19: simulation plus optimization (simpy 4.1.2, numpy 2.5.4, Python 3.12.12). Wall time 8.7 s.
Data: synthetic. Machine means 0.9 and 1.0, exponential, target 0.90 jobs per time unit. B from 1 (a Store cannot have capacity 0).

## Checks: PASS
1. Exact answer: balanced birth-death chain with B+2 cells, TH = mu2*(1-pi0). For B=1..8 (30 replications x 5000 time units) every simulated mean is inside its 95% interval of the exact value; the largest gap is 0.0038 (B=7, half-width 0.0043). See output.txt.
2. Chosen B = 5 (smallest estimated mean >= 0.90: 0.9176 +- 0.0045).
3. Independent longer run (fresh seeds, 50000 time units, 30 replications): B=5 0.9163 +- 0.0010, lower bound above 0.90: reaches target. Exact 0.9160.
4. Neighbour B=4 in the same long run: 0.8982 +- 0.0012, exact 0.8981: just below 0.90.

## Noise in the objective
In the first screen B=4 read 0.8977 +- 0.0041, whose interval contains the target 0.90 although the true value is 0.8981, i.e. 0.0019 short. A rule using one noisy mean can pick B=4 or B=5 depending on the seed; here it picked 5. Remedies shown: longer final runs, a rule on the interval (lower bound >= target), same seeds for all B (common random numbers; not used here). Also the answer depends on the exponential service assumption.
