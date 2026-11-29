"""Card 21: maintenance. Weekly condition Markov chain: 1 good, 2 fair, 3 poor, 4 bad, F failed.
No solver is called (a 4x4 linear solve and closed-form rates), so there is no solver time limit.
After the results a "검증" section prints one PASS/FAIL line per check; any FAIL exits with status 1."""
import sys
import numpy as np
# Assumed textbook-style numbers, invented here and not taken from the cited sources
# (provenance/2026-11-28-cards-1-2-10.md): weekly transition probabilities; wear only goes forward.
P = np.array([[.80,.15,0,0,.05],
              [0,.70,.20,0,.10],
              [0,0,.65,.25,.10],
              [0,0,0,.60,.40],
              [0,0,0,0,1.0]])           # F is absorbing: a failure ends the machine's life
Q = P[:4,:4]                             # moves among the four working states
Cf, Cp = 100.0, 20.0                     # cost of a failure replacement / of a planned replacement

# Expected weeks to failure from state 1: solve (I - Q) t = 1  (t_i = 1 + sum_j Q_ij t_j)
t = np.linalg.solve(np.eye(4) - Q, np.ones(4))
print("A expected weeks to failure from states 1..4:", np.round(t, 4))

# Verify by simulation: 200000 lives starting in state 1
rng = np.random.default_rng(1)
def life(maxage=10**9):
    s, age = 0, 0
    while s != 4 and age < maxage:
        s = rng.choice(5, p=P[s]); age += 1
    return age, s == 4                   # (weeks lived, failed?)
runs = [life() for _ in range(200_000)]
lives = np.array([r[0] for r in runs]); all_failed = all(r[1] for r in runs)
print(f"A simulated mean life: {lives.mean():.4f} +- {1.96*lives.std()/np.sqrt(len(lives)):.4f}")

# Policy 1, run to failure: cost per week = Cf / E[life]   (renewal-reward theorem)
print(f"B run-to-failure: {Cf/t[0]:.4f} per week")

# Policy 2, replace at week n if still alive (else at failure): rate = E[cost per cycle] / E[cycle length]
d = np.zeros(5); d[0] = 1; alive = []    # alive[k] = P(life > k) = P(not failed after k weeks)
for k in range(60):
    alive.append(d[:4].sum()); d = d @ P
alive = np.array(alive)
def rate(n):
    pfail = 1 - alive[n]                 # failed within n weeks
    return (Cp*alive[n] + Cf*pfail) / alive[:n].sum()   # E[min(life,n)] = sum_{k<n} P(life>k)
rates = {n: rate(n) for n in range(1, 41)}
n_best = min(rates, key=rates.get)
print(f"B fixed interval n=4,8,12,{n_best}:", {n: round(float(rates[n]), 4) for n in (4, 8, 12, n_best)})
print(f"B best interval n={n_best} weeks: {rates[n_best]:.4f} per week ({100*(1-rates[n_best]/(Cf/t[0])):.1f}% below run-to-failure)")

# Verify the cost rates: 10 independent runs of 100000 weeks per policy -> mean and 95% interval
def simulate(n, weeks=100_000):
    cost = clock = 0.0; s = age = 0
    while clock < weeks:
        s = rng.choice(5, p=P[s]); age += 1; clock += 1
        if s == 4: cost += Cf; s = age = 0
        elif n and age == n: cost += Cp; s = age = 0
    return cost / clock
sim_rates = {}
for name, n in (("run-to-failure", 0), (f"n={n_best}", n_best)):
    r = np.array([simulate(n) for _ in range(10)])
    sim_rates[name] = (r.mean(), 2.262*r.std(ddof=1)/np.sqrt(10))
    print(f"B simulated {name}: {r.mean():.4f} +- {2.262*r.std(ddof=1)/np.sqrt(10):.4f}")

# ---- 검증: one PASS/FAIL line per check; the tolerance or rule is printed, not the residual
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

check("P: every row sums to 1, no negative entry, F absorbing (tol 1e-12)",
      bool(np.all(np.abs(P.sum(axis=1) - 1) <= 1e-12) and np.all(P >= 0) and P[4, 4] == 1.0 and np.all(P[4, :4] == 0)))
check("A: first-step equations t = 1 + Q t hold for every state (tol 1e-12)", bool(np.all(np.abs(t - (1 + Q @ t)) <= 1e-12)))
t_hand = np.empty(4)                       # back-substitution by hand, from state 4 down to state 1
t_hand[3] = 1 / (1 - Q[3, 3])
for i in (2, 1, 0):
    t_hand[i] = (1 + Q[i, i + 1] * t_hand[i + 1]) / (1 - Q[i, i])
check("A: hand back-substitution t4, t3, t2, t1 = linear solve, every state (tol 1e-12)", bool(np.all(np.abs(t_hand - t) <= 1e-12)))
dd = np.zeros(5); dd[0] = 1; tail = 0.0       # E[life] = sum_k P(life > k): second route, 2000 terms
for k in range(2000):
    tail += dd[:4].sum(); dd = dd @ P
check("A: expected life from state 1 = sum of survival probabilities (tol 1e-9)", abs(tail - t[0]) <= 1e-9)
check("A: every one of the 200000 simulated lives ended in a failure (exact)", bool(all_failed))
check("A: simulated mean life inside its 95 % interval around the linear solve", abs(lives.mean() - t[0]) <= 1.96 * lives.std() / np.sqrt(len(lives)))

# B: cost rate for every n by the life-length distribution (no survival table): P(L = k) from the chain
dd = np.zeros(5); dd[0] = 1; pl = []
for k in range(1, 61):
    nxt = dd @ P; pl.append(nxt[4] - dd[4]); dd = nxt          # probability of failing exactly in week k
pl = np.array(pl)
def rate2(n):
    surv = 1 - pl[:n].sum()
    return (Cp * surv + Cf * (1 - surv)) / (np.arange(1, n + 1) @ pl[:n] + n * surv)
check("B: cost rate for every n = 1 to 40 by the life-length distribution (tol 1e-12)",
      bool(all(abs(rate2(n) - rates[n]) <= 1e-12 * (1 + rates[n]) for n in range(1, 41))))
check("B: best interval is the same by both routes (exact)", min(range(1, 41), key=rate2) == n_best)
check("B: run-to-failure rate = failure cost / expected life from the sum route (tol 1e-9)", abs(Cf / tail - Cf / t[0]) <= 1e-9)
check("B: simulated run-to-failure rate inside its 95 % interval around the formula", abs(sim_rates["run-to-failure"][0] - Cf / t[0]) <= sim_rates["run-to-failure"][1])
check(f"B: simulated n={n_best} rate inside its 95 % interval around the formula", abs(sim_rates[f"n={n_best}"][0] - rates[n_best]) <= sim_rates[f"n={n_best}"][1])

def repeat(seed):
    global rng
    rng = np.random.default_rng(seed)
    return [life()[0] for _ in range(300)] + [simulate(n_best, weeks=500)]
check("simulation reproducible: same seed gives the same lives and cost rate (exact)", repeat(5) == repeat(5))

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

