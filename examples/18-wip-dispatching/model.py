"""Card 18: one tool (machine), jobs arrive at random, queue in front of it.
M/M/1: arrivals every 1/lam on average, service 1/mu on average, one server.
We simulate it in SimPy and check against the closed forms:
   rho = lam/mu,  Wq = rho/(mu-lam),  W = 1/(mu-lam),  L = rho/(1-rho)  (Little: L = lam*W)
Then compare FIFO with shortest-job-first (SJF, non-preemptive) on the SAME arrivals and job sizes.
No solver is called: every run has a fixed horizon (HORIZON hours), so no time limit is needed.
After the results, a "검증" section prints one PASS/FAIL line per check (the rule is printed, not the residual);
any FAIL exits with status 1."""
import math, random, statistics as st, sys
import numpy as np, simpy
from scipy import integrate, stats

LAM, HORIZON, WARM, REPS = 1.0, 50_000.0, 5_000.0, 20   # jobs/hour, hours simulated, hours discarded

def make_jobs(rng, mu):                      # arrival times and service times, reused for both rules
    t, jobs = 0.0, []
    while t < HORIZON:
        t += rng.expovariate(LAM); jobs.append((t, rng.expovariate(mu)))
    return jobs

def simulate(jobs, rule):
    env = simpy.Environment(); tool = simpy.PriorityResource(env, capacity=1)
    waits, state = [], {"n": 0, "last": WARM, "area": 0.0, "arrived": 0, "departed": 0, "work": 0.0}
    def tick(delta):                         # time-average of jobs in system (queue + in service), after warm-up
        now = max(env.now, WARM)
        state["area"] += state["n"] * (now - state["last"]); state["last"] = now; state["n"] += delta
        state["arrived"] += delta > 0; state["departed"] += delta < 0
    def job(arrive, size):
        yield env.timeout(arrive); tick(+1)
        with tool.request(priority=size if rule == "SJF" else 0) as req:   # FIFO: all equal -> arrival order
            yield req
            if arrive >= WARM: waits.append(env.now - arrive)             # waiting time before service
            yield env.timeout(size)
        state["work"] += size                # service time of jobs that finished
        tick(-1)
    for a, s in jobs: env.process(job(a, s))
    env.run(until=HORIZON); tick(0)
    return st.mean(waits), state["area"] / (HORIZON - WARM), state

def ci(x):                                   # 95 % confidence interval of the mean across replications
    m, h = np.mean(x), stats.t.ppf(0.975, len(x) - 1) * st.stdev(x) / math.sqrt(len(x)); return m, h

def sjf_theory(mu):                          # Phipps/Schrage non-preemptive SJF, exponential sizes, numerical integral
    num = LAM * 2 / mu**2 / 2                # lam*E[S^2]/2
    f = lambda x: mu * math.exp(-mu * x) / (1 - LAM * (1 / mu - (x + 1 / mu) * math.exp(-mu * x))) ** 2
    return num * integrate.quad(f, 0, np.inf)[0]

TOL_LITTLE = 0.03                            # |L - lam*W| allowed, in jobs (rule in the 검증 section)
failed = []
def check(name, ok):                         # PASS/FAIL line: the rule is printed, not the residual
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)
verdicts = []

for rho in (0.5, 0.8, 0.95):
    mu = LAM / rho; res = {"FIFO": [], "SJF": []}
    for r in range(REPS):
        jobs = make_jobs(random.Random(1000 * r + int(100 * rho)), mu)
        for rule in res: res[rule].append(simulate(jobs, rule))
    Wq_t, L_t = rho / (mu - LAM), rho / (1 - rho)
    wq, wqh = ci([w for w, _, _ in res["FIFO"]]); L, Lh = ci([l for _, l, _ in res["FIFO"]])
    print(f"rho={rho}: FIFO Wq sim {wq:.3f}+-{wqh:.3f} theory {Wq_t:.3f} | L sim {L:.3f}+-{Lh:.3f} theory {L_t:.3f}"
          f" | Little lam*(Wq+1/mu) = {LAM*(wq+1/mu):.3f}")
    d = [a[0] - b[0] for a, b in zip(res["FIFO"], res["SJF"])]; dm, dh = ci(d)
    sj, sjh = ci([w for w, _, _ in res["SJF"]])
    sj_t = sjf_theory(mu)
    print(f"        SJF  Wq sim {sj:.3f}+-{sjh:.3f} theory {sj_t:.3f} | FIFO-SJF paired diff {dm:.3f}+-{dh:.3f}")
    # Verification data for this load (printed together after the results)
    tag = f"rho={rho}"
    check(f"{tag} FIFO Wq closed form inside the 95 % interval", abs(wq - Wq_t) <= wqh)
    check(f"{tag} FIFO L closed form inside the 95 % interval", abs(L - L_t) <= Lh)
    check(f"{tag} Little: |L - lam*(Wq + 1/mu)| <= {TOL_LITTLE:g}", abs(L - LAM * (wq + 1 / mu)) <= TOL_LITTLE)
    check(f"{tag} SJF Wq Phipps/Schrage value inside the 95 % interval", abs(sj - sj_t) <= sjh)
    # Reproducibility: the same seed gives the same replication again, to the last bit.
    again = simulate(make_jobs(random.Random(int(100 * rho)), mu), "FIFO")
    first = res["FIFO"][0]
    check(f"{tag} seed reproducibility, replication 1 re-run (exact)", again[0] == first[0] and again[1] == first[1])
    # Conservation: jobs counted in = out + still in the system; work done fits in the horizon; both rules see the same jobs.
    jobs0 = make_jobs(random.Random(int(100 * rho)), mu)
    n_in = sum(1 for a, _ in jobs0 if a <= HORIZON)
    ok = all(s["arrived"] == n_in and s["arrived"] - s["departed"] >= 0 and s["work"] <= HORIZON
             for s in (first[2], res["SJF"][0][2]))
    check(f"{tag} conservation: arrivals = departures + in system, work <= horizon, same jobs in both rules", ok)

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
