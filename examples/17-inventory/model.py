"""Card 17: inventory. Part A newsvendor (one season), Part B periodic-review DP (s,S).
No solver is called (closed form, numerical integration, a hand-written DP), so there is no solver time limit.
After the results a "검증" section prints one PASS/FAIL line per check; any FAIL exits with status 1."""
import sys
import numpy as np
from scipy.stats import norm, poisson
from scipy.integrate import quad

# ---- Part A: newsvendor. Manager: "how many do we make before the season, when demand is uncertain?"
mu, sd = 100.0, 20.0          # demand ~ Normal(100, 20) units
c, p, v = 4.0, 10.0, 1.0      # unit cost, selling price, salvage value of leftovers
Cu, Co = p - c, c - v         # lost margin per missing unit, loss per leftover unit
CR = Cu / (Cu + Co)           # critical ratio
Q_star = mu + sd * norm.ppf(CR)   # closed form: Q* = F^-1(CR)
print(f"A closed form: CR={CR:.4f}  Q*={Q_star:.3f}")

def profit_exact(Q):          # E[profit] by numerical integration of the demand density
    sold = quad(lambda d: min(d, Q) * norm.pdf(d, mu, sd), mu-8*sd, mu+8*sd)[0]
    return p*sold + v*(Q - sold) - c*Q

rng = np.random.default_rng(42)
D = np.maximum(rng.normal(mu, sd, 10**6), 0)       # 10^6 Monte Carlo demand draws
def profit_mc(Q):
    s = np.minimum(D, Q); return (p*s + v*(Q - s) - c*Q).mean()
mc_Q = profit_mc(Q_star); mc_se = (p*np.minimum(D,Q_star)+v*(Q_star-np.minimum(D,Q_star))-c*Q_star).std()/1e3
print(f"A Monte Carlo at Q*: {mc_Q:.3f} +- {1.96*mc_se:.3f}   integral: {profit_exact(Q_star):.3f}")
grid = np.arange(0, 201)
best = grid[np.argmax([profit_exact(q) for q in grid])]
best_mc = grid[np.argmax([profit_mc(q) for q in grid])]
print(f"A brute force over integer Q 0..200: exact-best={best}  MC-best={best_mc}")

# ---- Part B: 6-period periodic review, backlog allowed, fixed order cost -> (s,S) policy by DP
T, K, cu, h, b = 6, 20.0, 2.0, 1.0, 5.0      # periods, fixed cost per order, unit cost, holding, backlog per unit-period
lam = 5.0; dmax = 25; pd = poisson.pmf(np.arange(dmax+1), lam); pd[-1] += 1 - pd.sum()   # demand per period
lo, hi = -40, 40; X = np.arange(lo, hi+1)     # inventory position (negative = backlog)
V = np.zeros(len(X)); pol = []                # V[x] = cost-to-go; terminal cost 0
for t in range(T-1, -1, -1):
    Vn = np.empty(len(X)); order_to = np.empty(len(X), int)
    # expected holding/backlog cost + next value if we stand at level y after ordering
    G = np.array([sum(pd[d]*(h*max(y-d,0) + b*max(d-y,0) + V[min(max(y-d,lo),hi)-lo]) for d in range(dmax+1)) for y in X])
    for i, x in enumerate(X):
        cand = [(K*(y>x) + cu*(y-x) + G[j], y) for j, y in enumerate(X) if y >= x]
        Vn[i], order_to[i] = min(cand)
    V = Vn; pol.insert(0, order_to)
x0 = 0; print(f"B DP expected total cost from x0={x0}: {V[x0-lo]:.3f}")
for t in (0, 3, 5):
    s_ = max(x for x, y in zip(X, pol[t]) if y > x); S_ = pol[t][X.tolist().index(s_)] if s_ else 0
    ords = pol[t] > X; assert ords[X <= s_].all() and not ords[X > s_].any() and len(set(pol[t][ords])) == 1, "not (s,S)"
    print(f"B period {t+1}: order when stock <= s={s_}, order up to S={S_}")

# ---- Verify B by simulating the DP policy: 200000 independent 6-period runs
def simulate_policy(seed, N=200_000):
    rng = np.random.default_rng(seed)
    x = np.zeros(N, int); cost = np.zeros(N)
    for t in range(T):
        y = pol[t][np.clip(x, lo, hi) - lo]
        cost += K*(y > x) + cu*(y - x)
        d = rng.poisson(lam, N).clip(max=dmax)
        cost += h*np.maximum(y-d, 0) + b*np.maximum(d-y, 0)
        x = y - d
    return cost.mean(), 1.96*cost.std()/np.sqrt(N)
sim_mean, sim_half = simulate_policy(7)
print(f"B simulated cost: {sim_mean:.3f} +- {sim_half:.3f}")

# ---- 검증: one PASS/FAIL line per check; the tolerance or rule is printed, not the residual
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

check("A: demand cdf at Q* = critical ratio (tol 1e-12)", abs(norm.cdf((Q_star - mu) / sd) - CR) <= 1e-12)
check("A: best integer Q by integration is floor or ceiling of Q* (exact)", int(best) in (int(np.floor(Q_star)), int(np.ceil(Q_star))))
check("A: best integer Q by Monte Carlo = best by integration (exact)", int(best_mc) == int(best))
check("A: Monte Carlo profit at Q* inside its 95 % interval around the integral", abs(mc_Q - profit_exact(Q_star)) <= 1.96 * mc_se)
check("A: Monte Carlo reproducible, same seed gives the same draws (exact)",
      np.array_equal(np.maximum(np.random.default_rng(42).normal(mu, sd, 10**6), 0), D))
check("B: demand pmf sums to 1 (tol 1e-12)", abs(pd.sum() - 1) <= 1e-12)

def is_sS(po):
    """Order exactly when stock <= s, and always up to the same level S."""
    ords = po > X
    if not ords.any():
        return True
    s_ = X[ords].max()
    return bool(ords[X <= s_].all() and not ords[X > s_].any() and len(set(po[ords])) == 1)
check("B: policy is (s,S) in every one of the 6 periods (exact)", all(is_sS(po) for po in pol))

def eval_policy():
    """Expected cost of the DP policy from every start level, by pushing the state distribution forward (no DP, no sampling)."""
    out = np.zeros(len(X))
    for i0 in range(len(X)):
        dist = np.zeros(len(X)); dist[i0] = 1.0; total = 0.0
        for t in range(T):
            nxt = np.zeros(len(X))
            for i, x in enumerate(X):
                if dist[i] == 0: continue
                y = pol[t][i]
                total += dist[i] * (K * (y > x) + cu * (y - x)
                                    + sum(pd[d] * (h * max(y - d, 0) + b * max(d - y, 0)) for d in range(dmax + 1)))
                for d in range(dmax + 1):
                    nxt[min(max(y - d, lo), hi) - lo] += dist[i] * pd[d]
            dist = nxt
        out[i0] = total
    return out
check("B: forward evaluation of the DP policy = DP value at every start level (tol 1e-9)",
      bool(np.all(np.abs(eval_policy() - V) <= 1e-9 * (1 + np.abs(V)))))
check("B: simulated cost of the DP policy inside its 95 % interval around the DP value", abs(sim_mean - V[x0 - lo]) <= sim_half)
check("B: simulation reproducible, same seed gives the same cost (exact)", simulate_policy(7)[0] == sim_mean)

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
