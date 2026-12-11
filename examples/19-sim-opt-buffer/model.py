"""Card 19: simulation + optimization. Two machines in series, buffer of B jobs between them.
Question: what is the smallest buffer B that lets the line reach a target throughput?
No solver is called: every run has a fixed horizon, so no time limit is needed. After the results a "검증" section prints
one PASS/FAIL line per check (the rule is printed, not the residual); any FAIL exits with status 1."""
import sys
import simpy, numpy as np
LAST = {}                               # job counts of the latest run, for the conservation check
M1, M2, TARGET = 0.9, 1.0, 0.90        # mean service time (exponential) of machine 1 and 2; target jobs per time unit

def throughput(B, seed, horizon, warmup):
    rng = np.random.default_rng(seed); env = simpy.Environment()
    buf = simpy.Store(env, capacity=B)  # waiting space between the machines
    done = []                           # completion times at machine 2
    cnt = {"puts": 0, "gets": 0}        # jobs put into and taken out of the buffer
    def machine1():                     # never starves; blocked if the buffer is full after finishing a job
        while True:
            yield env.timeout(rng.exponential(M1))
            yield buf.put(1)            # waits here while the buffer is full (machine 1 is blocked)
            cnt["puts"] += 1
    def machine2():                     # waits for a job; never blocked downstream
        while True:
            yield buf.get()
            cnt["gets"] += 1
            yield env.timeout(rng.exponential(M2))
            done.append(env.now)
    env.process(machine1()); env.process(machine2()); env.run(until=horizon)
    LAST.update(puts=cnt["puts"], gets=cnt["gets"], in_buffer=len(buf.items), done=len(done))
    return sum(t > warmup for t in done) / (horizon - warmup)   # jobs per time unit after warm-up

def exact(B):                           # birth-death chain: B buffer + 1 in machine 2 + 1 blocked at machine 1 = B+2 cells
    rho, K = (1/M1) / (1/M2), B + 2
    pi = rho ** np.arange(K + 1); pi /= pi.sum()
    return (1/M2) * (1 - pi[0])

def estimate(B, reps, horizon, warmup, seed0):
    x = np.array([throughput(B, seed0 + r, horizon, warmup) for r in range(reps)])
    return x.mean(), 2.045 * x.std(ddof=1) / np.sqrt(reps)     # mean and 95% half-width (t, 29 d.f.)

print(f"target throughput {TARGET}; machine means {M1}, {M2}   (30 replications x 5000 time units, warm-up 500)")
chosen = None; table = {}
for B in range(1, 9):
    m, hw = estimate(B, 30, 5000, 500, 1000 * B); table[B] = (m, hw)
    print(f"B={B}: simulated {m:.4f} +- {hw:.4f}   exact {exact(B):.4f}")
    if chosen is None and m >= TARGET: chosen = B       # smallest B whose estimate reaches the target
print("chosen B (smallest estimate >= target):", chosen)

# Independent check of the chosen B and its neighbour: fresh seeds, 10x longer runs, 30 replications
long_run = {}
for B in (chosen - 1, chosen):
    m, hw = estimate(B, 30, 50000, 1000, 900_000 + B * 100); long_run[B] = (m, hw)
    print(f"verify B={B}: {m:.4f} +- {hw:.4f}  -> {'reaches' if m - hw >= TARGET else 'does NOT clearly reach'} {TARGET}  (exact {exact(B):.4f})")

# ---- 검증: one PASS/FAIL line per check; the tolerance or rule is printed, not the residual
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

def exact_generator(B):
    """Throughput from the global balance equations pi Q = 0, sum pi = 1 (second route to the exact value)."""
    K = B + 2; lam, mu = 1 / M1, 1 / M2
    G = np.zeros((K + 1, K + 1))
    for k in range(K):
        G[k, k + 1] += lam; G[k, k] -= lam           # a job arrives (machine 1 finishes into the system)
        G[k + 1, k] += mu; G[k + 1, k + 1] -= mu     # machine 2 finishes a job
    A = np.vstack([G.T, np.ones(K + 1)]); rhs = np.zeros(K + 2); rhs[-1] = 1
    pi = np.linalg.lstsq(A, rhs, rcond=None)[0]
    return mu * (1 - pi[0])

Bs = list(range(1, 9))
check("exact throughput by the closed form = global balance equations, B = 1 to 8 (tol 1e-12)",
      all(abs(exact(B) - exact_generator(B)) <= 1e-12 for B in Bs))
check("exact throughput never decreases when B grows, B = 1 to 8 (exact)", all(exact(B + 1) >= exact(B) for B in Bs[:-1]))
check("simulated throughput inside its 95 % interval around the exact value, B = 1 to 8", all(abs(m - exact(B)) <= hw for B, (m, hw) in table.items()))
smallest = next(B for B in Bs if exact(B) >= TARGET)
check("chosen B = smallest B whose exact throughput reaches the target (exact)", chosen == smallest)
(m5, h5), (m4, h4) = long_run[chosen], long_run[chosen - 1]
check("long run: lower end of the interval for the chosen B reaches the target", m5 - h5 >= TARGET)
check("long run: the B below the chosen one does not clearly reach the target", not (m4 - h4 >= TARGET))
check("long run: exact value inside the interval for both B", abs(m5 - exact(chosen)) <= h5 and abs(m4 - exact(chosen - 1)) <= h4)

def counts_ok(B):
    throughput(B, 12345, 2000, 200)
    return 0 <= LAST["puts"] - LAST["gets"] == LAST["in_buffer"] <= B and LAST["done"] <= LAST["gets"]
check("job counts: puts - gets = jobs left in the buffer, between 0 and B; completions <= gets, B = 1 to 8 (exact)", all(counts_ok(B) for B in Bs))
check("simulation reproducible: same seed gives the same throughput (exact)", throughput(5, 77, 2000, 200) == throughput(5, 77, 2000, 200))

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
