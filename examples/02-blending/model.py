"""Card 2 - blending and recipe ratios (LP). Invented textbook-style numbers, not taken from the cited sources
(provenance/2026-11-28-cards-1-2-10.md); no company data.

Manager's words: make 100 kg of a mix from three raw materials at the lowest cost,
as long as the mix meets the spec: active content >= 40 %, impurity <= 2.5 %.

    min   sum_j cost_j x_j
    s.t.  sum_j x_j = TOTAL                   (total)
          sum_j content_j x_j >= MIN_CONTENT  (content_spec)
          sum_j impurity_j x_j <= MAX_IMPURITY (impurity_spec)
          x_j >= 0

A weighted average of a fixed total is linear, which is why blending is an LP. The model is written in discopt
(the modelling layer), solved by discopt's own call, then checked by independent methods: a hand solve, exact vertex
enumeration, re-solves, the exported .mps in HiGHS (highspy) and SciPy.
"""
import sys
import tempfile
import time
import warnings
from itertools import combinations
from pathlib import Path

import numpy as np
import discopt
import discopt.modeling as dm
import highspy
from scipy.optimize import linprog

# discopt warns about every variable declared without an upper bound (x >= 0 is all the formulation says), so that
# one message is silenced; it does not change the model.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9        # tolerance of every check below
LIMIT = 60.0      # seconds allowed per solver call; the card-size run takes well under a second

cost = np.array([2.0, 5.0, 4.0])
content = np.array([0.20, 0.60, 0.40])    # active content, fraction per kg
impurity = np.array([0.05, 0.01, 0.04])   # impurity, fraction per kg
TOTAL, MIN_CONTENT, MAX_IMPURITY = 100.0, 40.0, 2.5
J = range(3)


def stop(message):
    """A solver that did not finish with an optimum never yields a printed result."""
    print("ERROR:", message)
    sys.exit(1)


def build(min_content=MIN_CONTENT, max_imp=MAX_IMPURITY):
    """The model, line by line as in the formulation."""
    m = dm.Model("blend")
    x = m.continuous("x", shape=(3,), lb=0)
    m.minimize(dm.sum(lambda j: cost[j] * x[j], over=J))
    m.subject_to(dm.sum(lambda j: x[j], over=J) == TOTAL, name="total")
    m.subject_to(dm.sum(lambda j: content[j] * x[j], over=J) >= min_content, name="content_spec")
    m.subject_to(dm.sum(lambda j: impurity[j] * x[j], over=J) <= max_imp, name="impurity_spec")
    return m, x


def solve(min_content=MIN_CONTENT, max_imp=MAX_IMPURITY):
    m, x = build(min_content, max_imp)
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return m, x, r


t = time.perf_counter(); m, x, r = solve(); t_d = time.perf_counter() - t
print(f"discopt {discopt.__version__}: status={r.status!r} ({t_d*1e3:.1f} ms)")
plan = np.asarray(r.value(x))
print("kg A,B,C =", np.round(plan, 4), " cost =", round(r.objective, 4))
print("content =", round(content @ plan, 4), " impurity =", round(impurity @ plan, 4))
# Sign convention: the dual of a spec row is the cost change per extra unit of the spec limit, read as a price: for
# the content spec (>=) the cost of one more kg of content demanded, for the impurity limit (<=) the cost saved per
# extra kg of impurity allowed.
d = r.constraint_duals
price = np.array([d["content_spec"], d["impurity_spec"]]) + 0.0
print("shadow price of content spec (cost per extra kg of content) =", round(price[0], 4))
print("shadow price of impurity spec =", round(price[1], 4))
gain_imp = r.objective - solve(max_imp=MAX_IMPURITY + 0.1)[2].objective      # cost saved by 0.1 kg more impurity
gain_con = solve(min_content=41.0)[2].objective - r.objective
print("re-solve with impurity limit +0.1 kg (small step, stays in the same basis): cost change =", round(-gain_imp, 4))
print("re-solve with content spec +1 kg (not binding): cost change =", round(gain_con, 4))

# Check: exact vertex enumeration. An LP optimum sits at a vertex, so pick 3 of the 6
# constraint rows (sum=100, content, impurity, A>=0, B>=0, C>=0): choose which are tight,
# solve each 3x3 system in floating point, keep the feasible ones, take the cheapest.
rows = [([1, 1, 1], TOTAL, "eq"), ([-c for c in content], -MIN_CONTENT, "le"),
        (list(impurity), MAX_IMPURITY, "le"), ([-1, 0, 0], 0, "le"),
        ([0, -1, 0], 0, "le"), ([0, 0, -1], 0, "le")]
best = None
for idx in combinations(range(6), 3):
    if 0 not in idx:
        continue                                      # the equality must be tight
    A = np.array([[float(v) for v in rows[i][0]] for i in idx]); b = [rows[i][1] for i in idx]
    if abs(np.linalg.det(A)) < 1e-12:
        continue
    v = np.linalg.solve(A, b)
    ok = all(np.dot(rw, v) <= rhs + 1e-9 or k == "eq" for rw, rhs, k in rows) and abs(v.sum() - TOTAL) < 1e-9
    if ok and (best is None or cost @ v < best[0] - 1e-12):
        best = (cost @ v, v)
print("vertex enumeration: kg =", np.round(best[1], 4), " cost =", round(best[0], 4))

# Hand solve: impurity binds and C = 0, so A + B = 100 and 0.05 A + 0.01 B = 2.5.
hand = np.append(np.linalg.solve([[1, 1], [impurity[0], impurity[1]]], [TOTAL, MAX_IMPURITY]), 0.0)

# The exported .mps, solved by HiGHS directly (HiGHS has no memory limit option; the time limit is set).
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "blend.mps"
    m.to_mps(str(path))
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT)
    h.readModel(str(path))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    sol = h.getSolution()
    names = [h.getRowName(i)[1] for i in range(h.getNumRow())]
    rd = dict(zip(names, sol.row_dual))
    mps = dict(obj=h.getInfo().objective_function_value, x=np.array(sol.col_value),
               # HiGHS row duals are dcost/drhs: for the <= row the saving per extra kg is minus the dual.
               dual=np.array([rd["content_spec"], -rd["impurity_spec"]]) + 0.0)

# Same model in SciPy: linprog takes only <= rows, so the content spec enters with its sign changed.
def scipy_blend(min_content=MIN_CONTENT, max_imp=MAX_IMPURITY):
    return linprog(cost, A_ub=[-content, impurity], b_ub=[-min_content, max_imp],
                   A_eq=[[1, 1, 1]], b_eq=[TOTAL], method="highs", options={"time_limit": LIMIT})


rs = scipy_blend()
if rs.status != 0:
    stop(f"SciPy linprog did not reach an optimum (status {rs.status}: {rs.message})")
rs_price = -rs.ineqlin.marginals + 0.0

# Verification: one line per check, tolerance printed (not the residual), every variable and every dual compared.
print("\n== 검증 ==")
failed = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name} (tol {TOL:g})")
    if not ok:
        failed.append(name)


close = lambda a, b: bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) <= TOL * (1 + np.abs(b))))
check("plan feasible: total, content, impurity, x >= 0",
      bool(abs(plan.sum() - TOTAL) <= TOL and content @ plan >= MIN_CONTENT - TOL
           and impurity @ plan <= MAX_IMPURITY + TOL and np.all(plan >= -TOL)))
check("hand solve (impurity binds, C = 0): kg, every material", close(hand, plan))
check("hand solve: cost", close(cost @ hand, r.objective))
check("vertex enumeration: kg, every material", close(best[1], plan))
check("vertex enumeration: cost", close(best[0], r.objective))
check("re-solve impurity limit +0.1 kg: saving = shadow price x 0.1", close(gain_imp, price[1] * 0.1))
check("re-solve content spec +1 kg: cost change = shadow price x 1", close(gain_con, price[0] * 1.0))
check("exported .mps in HiGHS: cost", close(mps["obj"], r.objective))
check("exported .mps in HiGHS: kg, every material", close(mps["x"], plan))
check("exported .mps in HiGHS: shadow prices, both specs", close(mps["dual"], price))
check("SciPy linprog: cost", close(rs.fun, r.objective))
check("SciPy linprog: kg, every material", close(rs.x, plan))
check("SciPy linprog: shadow prices, both specs", close(rs_price, price))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
