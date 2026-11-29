"""Card 1 - product mix under limited capacity (LP). Invented textbook-style numbers, not taken from the cited sources
(provenance/2026-11-28-cards-1-2-10.md); no company data.

Manager's words: three products A, B, C compete for hours on three machine groups.
How many of each should we make to earn the most, and what is one extra hour on each group worth?

    max   sum_j profit_j x_j
    s.t.  sum_j hours_ij x_j <= cap_i      for every machine group i   (named group1, group2, group3)
          x_j >= 0

The model is written in discopt (the modelling layer); solved by discopt's own call, then checked by independent
methods: re-solves, the dual LP, a hand solve, the exported .mps in HiGHS (highspy), SciPy and PuLP.
"""
import sys
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np
import discopt
import discopt.modeling as dm
import highspy
import pulp
from scipy.optimize import linprog

# discopt warns about every variable declared without an upper bound (an open bound is what the formulation says:
# x >= 0 only), so that one message is silenced; it does not change the model.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9        # tolerance of every check below
LIMIT = 60.0      # seconds allowed per solver call; the card-size run takes well under a second

profit = np.array([40.0, 30.0, 50.0])
hours = np.array([[2, 1, 3],      # machine group 1: hours per unit of A, B, C
                  [1, 2, 2],      # machine group 2
                  [3, 1, 1]], float)  # machine group 3
cap = np.array([100.0, 80.0, 90.0])  # hours available
J, I = range(3), range(3)


def stop(message):
    """A solver that did not finish with an optimum never yields a printed result."""
    print("ERROR:", message)
    sys.exit(1)


def build(cap):
    """The model, line by line as in the formulation. Omitting ub keeps the bound open (ub=np.inf warns)."""
    m = dm.Model("mix")
    x = m.continuous("x", shape=(3,), lb=0)
    m.maximize(dm.sum(lambda j: profit[j] * x[j], over=J))
    for i in I:
        m.subject_to(dm.sum(lambda j: hours[i, j] * x[j], over=J) <= cap[i], name=f"group{i + 1}")
    return m, x


def solve(cap):
    m, x = build(cap)
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return m, x, r


t = time.perf_counter(); m, x, r = solve(cap); t_d = time.perf_counter() - t
print(f"discopt {discopt.__version__}: status={r.status!r} ({t_d*1e3:.1f} ms)")
plan = np.asarray(r.value(x))
print("plan A,B,C =", np.round(plan, 4), " profit =", round(r.objective, 4))
duals = np.array([r.constraint_duals[f"group{i + 1}"] for i in I])
print("shadow prices (profit per extra hour) =", np.round(duals, 4))

# Check 1: add one hour to each group in turn and re-solve.
gains = []
for i in I:
    c2 = cap.copy(); c2[i] += 1
    gains.append(solve(c2)[2].objective - r.objective)
    print(f"  +1 h on group {i+1}: profit gain = {gains[i]:.4f}  (shadow price {duals[i]:.4f})")

# Check 2: solve the dual LP: min cap.y  s.t.  hours^T y >= profit, y >= 0.
dual = dm.Model("dual")
y = dual.continuous("y", shape=(3,), lb=0)
dual.minimize(dm.sum(lambda i: cap[i] * y[i], over=I))
for j in J:
    dual.subject_to(dm.sum(lambda i: hours[i, j] * y[i], over=I) >= profit[j], name=f"product{'ABC'[j]}")
rd = dual.solve(time_limit=LIMIT)
if rd.status != "optimal":
    stop(f"dual LP did not reach an optimum (status {rd.status})")
y_val = np.asarray(rd.value(y))
print("dual LP: y =", np.round(y_val, 4), " dual objective =", round(rd.objective, 4))

# Check 3: all three groups are fully used, so the plan solves hours @ x = cap exactly.
hand = np.linalg.solve(hours, cap)
print("hand solve of 3x3 system:", hand)

# Check 4: the exported .mps, solved by HiGHS directly (HiGHS has no memory limit option; the time limit is set).
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "mix.mps"
    m.to_mps(str(path))
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT)
    h.readModel(str(path))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    sol = h.getSolution()
    # The file keeps MAX, so HiGHS reports objective and row duals in the profit sense.
    mps = dict(obj=h.getInfo().objective_function_value, x=np.array(sol.col_value), dual=np.array(sol.row_dual))

# Same model in SciPy: linprog minimises, so maximise by negating the profit; marginals flip sign as well.
rs = linprog(-profit, A_ub=hours, b_ub=cap, method="highs", options={"time_limit": LIMIT})
if rs.status != 0:
    stop(f"SciPy linprog did not reach an optimum (status {rs.status}: {rs.message})")

# Same model in PuLP, solved by HiGHS (PuLP 4.2: HiGHS() uses highspy; CBC is no longer bundled).
pm = pulp.LpProblem("mix", pulp.LpMaximize)
px = [pm.add_variable(n, lowBound=0) for n in "ABC"]   # PuLP 4: variables are created by the problem
pm += pulp.lpSum(profit[j] * px[j] for j in J)
for i in I:
    pm += pulp.lpSum(hours[i, j] * px[j] for j in J) <= cap[i], f"group{i+1}"
t = time.perf_counter(); status = pm.solve(pulp.HiGHS(msg=False, timeLimit=LIMIT)); t_pl = time.perf_counter() - t
if status.status.name != "Optimal":
    stop(f"PuLP + HiGHS did not reach an optimum (status {status.status.name})")
print(f"PuLP {pulp.__version__} + HiGHS: {status.status.name} ({t_pl*1e3:.1f} ms)")
p_plan = np.array([v.value() for v in px])
p_duals = np.array([pm.get_constraint_by_name(f"group{i+1}").pi for i in I])
print("plan =", [v.value() for v in px], " profit =", pulp.value(pm.objective))
print("PuLP duals (pi) =", p_duals.tolist())

# Verification: one line per check, tolerance printed (not the residual), every variable and every dual compared.
print("\n== 검증 ==")
failed = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name} (tol {TOL:g})")
    if not ok:
        failed.append(name)


close = lambda a, b: bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) <= TOL * (1 + np.abs(b))))
check("plan feasible: hours <= capacity, x >= 0", bool(np.all(hours @ plan <= cap + TOL) and np.all(plan >= -TOL)))
check("+1 h re-solve gain = shadow price, every group", close(gains, duals))
check("dual LP objective = primal objective", close(rd.objective, r.objective))
check("dual LP y = shadow prices, every group", close(y_val, duals))
check("hand solve of hours @ x = cap = plan, every product", close(hand, plan))
check("exported .mps in HiGHS: objective", close(mps["obj"], r.objective))
check("exported .mps in HiGHS: x, every product", close(mps["x"], plan))
check("exported .mps in HiGHS: row duals, every group", close(mps["dual"], duals))
check("SciPy linprog: objective", close(-rs.fun, r.objective))
check("SciPy linprog: x, every product", close(rs.x, plan))
check("SciPy linprog: shadow prices, every group", close(-rs.ineqlin.marginals, duals))
check("PuLP + HiGHS: objective", close(pulp.value(pm.objective), r.objective))
check("PuLP + HiGHS: x, every product", close(p_plan, plan))
check("PuLP + HiGHS: duals, every group", close(p_duals, duals))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
