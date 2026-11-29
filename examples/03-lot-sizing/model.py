"""Card 3: one product, 8 weeks, setup cost + holding cost (synthetic numbers).

    min   sum_t ( S y_t + H I_t )
    s.t.  I_{t-1} + x_t = D_t + I_t     for every week t   (balance_t)
          x_t <= M_t y_t                for every week t   (link_t)      big-M: no output without a setup
          x_t, I_t >= 0,  y_t in {0, 1}                    (capacitated variant: M_t = CAP)

The model is written in discopt (the modelling layer) and solved by discopt's own call. It is checked by independent
methods: the exported .mps in HiGHS (highspy) and in SCIP (pyscipopt), the same model written in PuLP (PuLP + HiGHS,
PuLP + SCIP_PY), the Wagner-Whitin DP, a naive rule, and a brute force over all 2^8 setup patterns for the
capacitated variant."""
import itertools, sys, tempfile, time, warnings
from pathlib import Path

import numpy as np
import discopt
import discopt.modeling as dm
import highspy
import pulp
import pyscipopt

# discopt warns about every variable declared without an upper bound (x, I >= 0 is all the formulation says), so that
# one message is silenced; it does not change the model.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9                  # tolerance of every check below
GAP_MAX = 1e-9              # a MIP result with a larger relative gap is not printed as an optimum
LIMIT = 60.0                # seconds allowed per solver call; the card-size run takes well under a second
SCIP_MEMORY_MB = 4000.0     # SCIP memory limit (MB); HiGHS and discopt have no memory option, only the time limit

D = [20, 50, 10, 50, 50, 10, 20, 40]    # weekly demand (units)
S, H = 100.0, 1.0                        # setup cost per run, holding cost per unit-week
T = len(D)
W = range(T)
CAP = 90                                 # capacity per week, used in the capacitated variant


def stop(message):
    """A solver that did not finish with a proven optimum never yields a printed result."""
    print("ERROR:", message)
    sys.exit(1)


def build(cap=None, bigM=None, relax=False):
    """The model, line by line as in the formulation. relax=True lets y run over [0, 1] (LP relaxation)."""
    m = dm.Model("lot")
    x = m.continuous("x", shape=(T,), lb=0)                                         # units produced in week t
    I = m.continuous("I", shape=(T,), lb=0)                                         # stock at end of week t
    y = m.continuous("y", shape=(T,), lb=0, ub=1) if relax else m.binary("y", shape=(T,))   # 1 if we set up in week t
    m.minimize(dm.sum(lambda t: S * y[t] + H * I[t], over=W))                       # setups + holding
    for t in W:
        prev = I[t - 1] if t else 0
        m.subject_to(prev + x[t] == D[t] + I[t], name=f"balance_{t}")              # stock balance
        M = bigM or cap or sum(D[t:])                                               # big-M: no output without a setup
        m.subject_to(x[t] <= M * y[t], name=f"link_{t}")
    return m, x, I, y


def solve(cap=None, bigM=None, relax=False):
    """discopt's own call; gap_tolerance=0 asks for a proven optimum like gapRel=0 below."""
    m, x, I, y = build(cap, bigM, relax)
    t0 = time.perf_counter()
    r = m.solve(time_limit=LIMIT, gap_tolerance=0.0)
    secs = time.perf_counter() - t0
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    if not relax and r.gap is not None and r.gap > GAP_MAX:
        stop(f"discopt stopped with gap {r.gap:g}")
    res = dict(obj=round(r.objective, 6), x=[round(float(v)) for v in np.asarray(r.value(x))],
               status=r.status, gap=r.gap, bound=r.bound, secs=round(secs, 4))
    vec = np.concatenate([np.asarray(r.value(v), float).ravel() for v in (x, I, y)])   # x, I, y in file column order
    return m, res, vec


def mip(solver, cap=None, bigM=None, relax=False):
    """The same model in PuLP, as an independent formulation."""
    m = pulp.LpProblem("lot", pulp.LpMinimize)
    # PuLP 4.x: variables are created through the problem (pulp.LpVariable(...) no longer takes arguments)
    x = [m.add_variable(f"x{t}", lowBound=0) for t in W]            # units produced in week t
    I = [m.add_variable(f"I{t}", lowBound=0) for t in W]            # stock at end of week t
    y = [m.add_variable(f"y{t}", cat="Continuous" if relax else "Binary", upBound=1 if relax else None) for t in W]   # 1 if we set up in week t
    m += pulp.lpSum(S * y[t] + H * I[t] for t in W)                 # objective: setups + holding
    for t in W:
        prev = I[t - 1] if t else 0
        m += prev + x[t] == D[t] + I[t]                             # stock balance
        bigM_t = bigM or cap or sum(D[t:])                          # big-M: no output without a setup
        m += x[t] <= bigM_t * y[t]
    t0 = time.perf_counter()
    st = m.solve(solver)
    dt = time.perf_counter() - t0
    if st.status_str != "Optimal" or (st.gap_rel is not None and st.gap_rel > GAP_MAX):
        stop(f"PuLP solve ended {st.status_str} (gap {st.gap_rel}, limit {LIMIT:g} s)")
    model_status = getattr(getattr(m, "solverModel", None), "getStatus", None)
    if callable(model_status) and model_status() != "optimal":
        stop(f"PuLP solver model ended {model_status()} (limit {LIMIT:g} s)")
    out = dict(obj=round(pulp.value(m.objective), 6), x=[round(v.value()) for v in x],
               status=st.status_str, gap=st.gap_rel, bound=st.best_bound, secs=round(dt, 4))
    return out, np.array([v.value() for v in x + I + y])


def highs_file(model, relax=False):
    """The exported .mps, solved by HiGHS directly (HiGHS has no memory limit option; the time limit is set)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lot.mps"
        model.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)
        h.setOptionValue("mip_rel_gap", 0.0)
        h.readModel(str(path))
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
        return h.getInfo().objective_function_value, np.array(h.getSolution().col_value)


def scip_file(model):
    """The exported .mps, solved by SCIP (pyscipopt) with a time limit and a memory limit."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lot.mps"
        model.to_mps(str(path))
        s = pyscipopt.Model()
        s.hideOutput()
        s.setParam("limits/time", LIMIT)
        s.setParam("limits/memory", SCIP_MEMORY_MB)
        s.setParam("limits/gap", 0.0)
        s.readProblem(str(path))
        s.optimize()
        if s.getStatus() != "optimal":
            stop(f"SCIP on the exported file ended {s.getStatus()} (limits {LIMIT:g} s, {SCIP_MEMORY_MB:g} MB)")
        names = {v.name: s.getVal(v) for v in s.getVars()}
        cols = [f"{n}_{t}" for n in "xIy" for t in W]
        return s.getObjVal(), np.array([names[c] for c in cols])


def cost(plan_x):
    """Cost of a production plan; None if some week runs short of stock."""
    inv, c = 0, 0
    for t in W:
        inv += plan_x[t] - D[t]
        if inv < -1e-9:
            return None
        c += S * (plan_x[t] > 0) + H * inv
    return c


def wagner_whitin():
    # f[j] = cheapest cost to cover weeks j..T-1 given stock is empty at start of week j
    f = [0.0] * (T + 1); choice = [0] * T
    for j in range(T - 1, -1, -1):
        best = None
        for k in range(j + 1, T + 1):        # produce in week j to cover weeks j..k-1
            hold = sum(H * (u - j) * D[u] for u in range(j, k))
            v = S + hold + f[k]
            if best is None or v < best: best, choice[j] = v, k
        f[j] = best
    plan, j = [0] * T, 0
    while j < T: plan[j] = sum(D[j:choice[j]]); j = choice[j]
    return f[0], plan


def brute_capacitated():
    best = None
    for pat in itertools.product([0, 1], repeat=T):
        # for a fixed setup pattern, produce as late as possible (just-in-time within capacity):
        # greedy backward fill is optimal for fixed pattern (holding cost is minimised by late production)
        need, x = 0, [0] * T
        for t in range(T - 1, -1, -1):
            need += D[t]
            q = min(need, CAP) if pat[t] else 0
            x[t] = q; need -= q
        if need > 0: continue
        c = cost(x)
        if c is not None and (best is None or c < best[0]): best = (c, x)
    return best


def expand(plan_x):
    """x, I, y of a production plan (y = 1 where x > 0), in the column order of the exported file."""
    inv = np.cumsum(np.array(plan_x, float) - np.array(D, float))
    return np.concatenate([np.array(plan_x, float), inv, (np.array(plan_x) > 0).astype(float)])


def feasible(vec, cap=None):
    """A solution vector (x, I, y) against every constraint of the formulation."""
    x, I, y = vec[:T], vec[T:2 * T], vec[2 * T:]
    prev = np.concatenate([[0.0], I[:-1]])
    big = np.array([(cap or sum(D[t:])) for t in W], float)
    return bool(np.all(np.abs(prev + x - np.array(D) - I) <= TOL) and np.all(x <= big * y + TOL)
                and np.all(x >= -TOL) and np.all(I >= -TOL) and np.all(np.abs(y - y.round()) <= TOL))


print(f"demand {D}  S={S} H={H}")
md, rd, vd = solve(); print(f"discopt {discopt.__version__} uncapacitated :", rd)
hi = pulp.HiGHS(msg=False, timeLimit=LIMIT, gapRel=0)
r, vh = mip(hi); print("PuLP + HiGHS uncapacitated :", r)
sc = pulp.SCIP_PY(msg=False, timeLimit=LIMIT, gapRel=0, options=[f"limits/memory={SCIP_MEMORY_MB}"])
rs, vs = mip(sc); print("PuLP + SCIP_PY uncapacitated :", rs)
ww = wagner_whitin(); print("Wagner-Whitin DP    :", ww)
naive = cost(D); print("naive every week    :", naive, " gap vs optimum = %.1f%%" % (100 * (naive - rd["obj"]) / rd["obj"]))
mdc, rdc, vdc = solve(cap=CAP); print(f"discopt cap={CAP}        :", rdc)
rc, vc = mip(pulp.HiGHS(msg=False, timeLimit=LIMIT, gapRel=0), cap=CAP); print(f"PuLP + HiGHS cap={CAP}        :", rc)
bf = brute_capacitated(); print("brute force 2^8 cap :", bf)
relax = {}
for label, bm in (("tight big-M (remaining demand)", None), ("loose big-M = 1000", 1000)):
    mr, rr, _ = solve(bigM=bm, relax=True)
    relax[label] = (mr, rr["obj"])
    print("LP relaxation,", label, "->", rr["obj"], "(true optimum 480)")
print("MIP optimality gap requested 0, status", r["status"])

# Exported files: the same model in HiGHS and in SCIP, uncapacitated and capacitated, and the relaxations in HiGHS.
h_obj, h_vec = highs_file(md); s_obj, s_vec = scip_file(md)
hc_obj, hc_vec = highs_file(mdc); sc_obj, sc_vec = scip_file(mdc)

# Verification: one line per check, tolerance or rule printed (not the residual), every variable compared.
print("\n== 검증 ==")
failed = []


def check(name, ok, rule=None):
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule or f'tol {TOL:g}'})")
    if not ok:
        failed.append(name)


close = lambda a, b: bool(np.all(np.abs(np.asarray(a, float) - np.asarray(b, float)) <= TOL * (1 + np.abs(np.asarray(b, float)))))
ww_vec = expand(ww[1])
check("discopt uncapacitated: balance, big-M link, x, I >= 0, y binary", feasible(vd))
check("discopt uncapacitated: gap and bound close (gap 0, bound = cost)", close(rd["gap"], 0.0) and close(rd["bound"], rd["obj"]))
check("Wagner-Whitin: cost", close(ww[0], rd["obj"]))
check("Wagner-Whitin: x, I, y, every week", close(ww_vec, vd))
check("exported .mps in HiGHS: cost", close(h_obj, rd["obj"]))
check("exported .mps in HiGHS: x, I, y, every week", close(h_vec, vd))
check("exported .mps in SCIP: cost", close(s_obj, rd["obj"]))
check("exported .mps in SCIP: x, I, y, every week", close(s_vec, vd))
check("PuLP + HiGHS: cost", close(r["obj"], rd["obj"]))
check("PuLP + HiGHS: x, I, y, every week", close(vh, vd))
check("PuLP + SCIP_PY: cost", close(rs["obj"], rd["obj"]))
check("PuLP + SCIP_PY: x, I, y, every week", close(vs, vd))
check("naive rule costs more than the optimum", naive > rd["obj"], "strictly greater")
# Capacitated: several plans can have the same cost (HiGHS and the brute force give different ones), so each plan is
# checked against every constraint and its cost is recomputed, and the costs are compared.
check("discopt capacitated: balance, link with M = capacity, x <= capacity, y binary", feasible(vdc, CAP) and bool(np.all(vdc[:T] <= CAP + TOL)))
check("discopt capacitated: cost recomputed from the plan", close(cost(vdc[:T]), rdc["obj"]))
check("brute force 2^8: cost", close(bf[0], rdc["obj"]))
check("brute force 2^8: plan feasible, cost recomputed", feasible(expand(bf[1]), CAP) and close(cost(bf[1]), rdc["obj"]))
check("exported .mps in HiGHS, capacitated: cost", close(hc_obj, rdc["obj"]))
check("exported .mps in HiGHS, capacitated: plan feasible, cost recomputed", feasible(hc_vec, CAP) and close(cost(hc_vec[:T]), rdc["obj"]))
check("exported .mps in SCIP, capacitated: cost", close(sc_obj, rdc["obj"]))
check("exported .mps in SCIP, capacitated: plan feasible, cost recomputed", feasible(sc_vec, CAP) and close(cost(sc_vec[:T]), rdc["obj"]))
check("PuLP + HiGHS, capacitated: cost", close(rc["obj"], rdc["obj"]))
check("PuLP + HiGHS, capacitated: plan feasible, cost recomputed", feasible(vc, CAP) and close(cost(vc[:T]), rdc["obj"]))
for label, (mr, obj) in relax.items():
    check(f"LP relaxation ({label}): exported .mps in HiGHS", close(highs_file(mr)[0], obj))
    check(f"LP relaxation ({label}): at most the true optimum", obj <= rd["obj"] + TOL)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
