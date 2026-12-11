"""Card 23 - blending through a shared tank (pooling): bilinear, so no longer an LP.

Manager's words: three feed lots (A, B, C) differ in contaminant level. A and B may be run into
one shared tank first (the pool); C comes from its own tank. Two products leave the plant, each
with a contaminant limit and a price. How much of each lot to buy, and how much of the pool
and of C goes into each product, to maximise profit?

This is the Haverly pooling problem as published in MINLPLib (instance `haverly`, 12 variables,
data CC-BY 4.0 per minlplib.org/doc.html). Names are shop-floor stand-ins; no real process.

  feeds   : A  cost 6 /unit, contaminant 3 %      B  cost 16, 1 %      C  cost 10, 2 %
  products: X  price 9,  at most 100 units, contaminant <= 2.5 %
            Y  price 15, at most 200 units, contaminant <= 1.5 %
  A and B go into the pool tank; the pool then feeds X and/or Y. C goes straight to X and/or Y.
  Pool contaminant q (%) = (3*A + 1*B) / (flow out of the pool). That is a ratio of flows,
  so every product-limit row contains the product "pool flow x q": bilinear.

Mapping to MINLPLib variables: x3=A, x4=B, x5=C bought, x6=X made, x7=Y made, x8=C->X, x9=C->Y,
x10=pool->X, x11=pool->Y, x12=q. Objective there: minimise x1 - x2 = cost - revenue = -profit.
"""
from pathlib import Path
from urllib.request import urlopen
import numpy as np
from pyscipopt import Model
from scipy.optimize import linprog, minimize

HERE = Path(__file__).resolve().parent
CACHE = HERE / ".cache"
URL = "https://minlplib.org/lp/haverly.lp"
PUBLISHED_PRIMAL = -400.0      # minlplib.org/haverly.html "Primal Bounds -400."
PUBLISHED_DUAL = {"ANTIGONE": -600.0, "BARON": -400.0000004, "COUENNE": -400.0, "GUROBI": -400.0,
                  "LINDO": -400.0, "SCIP": -400.0000019}

# ---- data -------------------------------------------------------------------------------------
COST = dict(A=6.0, B=16.0, C=10.0)
S_A, S_B, S_C = 3.0, 1.0, 2.0
PRICE = dict(X=9.0, Y=15.0)
CAP = dict(X=100.0, Y=200.0)
LIM = dict(X=2.5, Y=1.5)
Q_LO, Q_HI = S_B, S_A          # a mix of A and B cannot be cleaner than B or dirtier than A
NAMES = ["A", "B", "C->X", "C->Y", "pool->X", "pool->Y"]


def show(x, q=None):
    s = "  ".join(f"{n}={round(float(v), 2) + 0.0:.2f}" for n, v in zip(NAMES, x))
    return s + (f"  q={q:.3f}" if q is not None else "")


def profit(x):
    A, B, cx, cy, px, py = x
    return PRICE["X"] * (cx + px) + PRICE["Y"] * (cy + py) - COST["A"] * A - COST["B"] * B - COST["C"] * (cx + cy)


def unpack(m, v):
    return np.array([m.getVal(v[k]) for k in ("A", "B", "cx", "cy", "px", "py")]), m.getVal(v["q"])


# ---- 1. global solve with SCIP ----------------------------------------------------------------
def build_scip(q_min=Q_LO):
    m = Model("pooling")
    m.hideOutput()
    v = {}
    for k, hi in (("A", None), ("B", None), ("cx", CAP["X"]), ("cy", CAP["Y"]), ("px", CAP["X"]), ("py", CAP["Y"])):
        v[k] = m.addVar(k, lb=0, ub=hi)
    v["q"] = m.addVar("q", lb=q_min, ub=Q_HI)
    m.addCons(v["A"] + v["B"] == v["px"] + v["py"])                      # pool balance
    m.addCons(S_A * v["A"] + S_B * v["B"] == v["q"] * (v["px"] + v["py"]))  # bilinear: pool contaminant
    m.addCons(v["cx"] + v["px"] <= CAP["X"])
    m.addCons(v["cy"] + v["py"] <= CAP["Y"])
    m.addCons(S_C * v["cx"] + v["q"] * v["px"] <= LIM["X"] * (v["cx"] + v["px"]))   # bilinear
    m.addCons(S_C * v["cy"] + v["q"] * v["py"] <= LIM["Y"] * (v["cy"] + v["py"]))   # bilinear
    obj = m.addVar("obj", lb=None)
    m.addCons(obj == COST["A"] * v["A"] + COST["B"] * v["B"] + COST["C"] * (v["cx"] + v["cy"])
              - PRICE["X"] * (v["cx"] + v["px"]) - PRICE["Y"] * (v["cy"] + v["py"]))
    m.setObjective(obj, "minimize")
    return m, v


print("== 1. SCIP, global solve (spatial branch and bound) ==")
m, v = build_scip()
m.optimize()
x_g, q_g = unpack(m, v)
print(f"status {m.getStatus()}: objective (cost - revenue) {m.getObjVal():.4f}, published primal bound {PUBLISHED_PRIMAL:.0f}; profit {-m.getObjVal():.4f}")
print("plan:", show(x_g, q_g))
print(f"SCIP dual bound on the objective {m.getDualbound():.4f}, gap {m.getGap():.2e}")
print(f"check: profit recomputed from the plan = {profit(x_g):.4f}")

# the same model read from the published MINLPLib file, as a check on my transcription
CACHE.mkdir(exist_ok=True)
lp_file = CACHE / "haverly.lp"
if not lp_file.exists():
    lp_file.write_bytes(urlopen(URL, timeout=60).read())
mf = Model("haverly_file")
mf.hideOutput()
mf.readProblem(str(lp_file))
mf.optimize()
print(f"MINLPLib file haverly.lp, SCIP: status {mf.getStatus()}, objective {mf.getObjVal():.4f}")

# the best plan inside the "dirty pool" region q >= 2.5 (a second valley)
m2, v2 = build_scip(q_min=2.5)
m2.optimize()
x2, q2 = unpack(m2, v2)
print(f"SCIP restricted to pool contaminant q >= 2.5: profit {-m2.getObjVal():.4f}")
print("plan:", show(x2, q2))

# ---- 2. LP at a fixed pool quality, and the sequential LP ("recursion") ------------------------
def lp_fixed_q(q):
    """With q fixed the rows are linear: an LP in (A, B, C->X, C->Y, pool->X, pool->Y)."""
    c = np.array([COST["A"], COST["B"], COST["C"] - PRICE["X"], COST["C"] - PRICE["Y"], -PRICE["X"], -PRICE["Y"]])
    A_eq = [[S_A, S_B, 0, 0, -q, -q], [1, 1, 0, 0, -1, -1]]
    A_ub = [[0, 0, S_C - LIM["X"], 0, q - LIM["X"], 0], [0, 0, 0, S_C - LIM["Y"], 0, q - LIM["Y"]],
            [0, 0, 1, 0, 1, 0], [0, 0, 0, 1, 0, 1]]
    return linprog(c, A_ub=A_ub, b_ub=[0, 0, CAP["X"], CAP["Y"]], A_eq=A_eq, b_eq=[0, 0], method="highs")


def slp(q0, iters=100):
    """Guess q, solve the LP, recompute q from the pool flows, repeat until q stops moving."""
    q = q0
    for _ in range(iters):
        r = lp_fixed_q(q)
        flow = r.x[4] + r.x[5]
        q_new = (S_A * r.x[0] + S_B * r.x[1]) / flow if flow > 1e-9 else q
        if abs(q_new - q) < 1e-9:
            break
        q = q_new
    return q, -r.fun, r.x


print("\n== 2. Sequential LP: guess q, solve an LP, update q ==")
ends = {}
for q0 in np.round(np.arange(1.0, 3.0001, 0.1), 1):
    q, pr, x = slp(float(q0))
    ends.setdefault(round(pr, 2) + 0.0, []).append(float(q0))
    if q0 in (1.0, 1.5, 2.0, 2.5, 3.0):
        print(f"start q0={q0:.1f}: stops at q={q:.3f}, profit {pr + 0.0:.2f}  [{show(x)}]")
print("all 21 starts q0 = 1.0, 1.1, ..., 3.0, grouped by the profit they stop at:")
for pr in sorted(ends, reverse=True):
    print(f"  profit {pr + 0.0:7.2f}: {len(ends[pr])} starts ({ends[pr][0]:.1f} ... {ends[pr][-1]:.1f})")

# ---- 3. local NLP from many starts (SciPy SLSQP) ------------------------------------------------
def nlp_local(z0):
    f = lambda z: -profit(z[:6])
    cons = [{"type": "eq", "fun": lambda z: S_A * z[0] + S_B * z[1] - z[6] * (z[4] + z[5])},
            {"type": "eq", "fun": lambda z: z[0] + z[1] - z[4] - z[5]},
            {"type": "ineq", "fun": lambda z: LIM["X"] * (z[2] + z[4]) - S_C * z[2] - z[6] * z[4]},
            {"type": "ineq", "fun": lambda z: LIM["Y"] * (z[3] + z[5]) - S_C * z[3] - z[6] * z[5]},
            {"type": "ineq", "fun": lambda z: CAP["X"] - z[2] - z[4]},
            {"type": "ineq", "fun": lambda z: CAP["Y"] - z[3] - z[5]}]
    bnds = [(0, None)] * 6 + [(Q_LO, Q_HI)]
    r = minimize(f, np.asarray(z0, float), constraints=cons, bounds=bnds, method="SLSQP",
                 options={"maxiter": 500, "ftol": 1e-12})
    viol = max([abs(c["fun"](r.x)) for c in cons[:2]] + [max(0.0, -c["fun"](r.x)) for c in cons[2:]])
    return r, viol


print("\n== 3. Local NLP (SciPy SLSQP) ==")
for name, z0 in (("start 1: all lots 50/50, q=1.5", [50, 50, 0, 0, 50, 50, 1.5]),
                 ("start 2: A=50, C->X=50, pool->X=50, q=3", [50, 0, 50, 0, 50, 0, 3.0]),
                 ("start 3: nothing bought, q=2", [0, 0, 0, 0, 0, 0, 2.0])):
    r, viol = nlp_local(z0)
    print(f"{name}: profit {-r.fun + 0.0:.4f} (all constraints met to 1e-9: {viol < 1e-9})  [{show(r.x[:6], r.x[6])}]")
for q0 in (1.5, 2.5):                       # polish the sequential-LP stopping points with the NLP solver
    q_s, pr_s, x_s = slp(q0)
    r, viol = nlp_local(np.r_[x_s, q_s])
    print(f"SLSQP started at the sequential-LP stop for q0={q0:.1f} (profit {pr_s:.2f}): moves on to profit {-r.fun + 0.0:.4f}")
rng = np.random.default_rng(0)
N = 200
tally = {"400": 0, "100": 0, "0": 0, "other": 0}
for _ in range(N):
    z0 = np.r_[rng.uniform(0, 100, 6), rng.uniform(Q_LO, Q_HI)]
    r, viol = nlp_local(z0)
    p = -r.fun
    if not r.success or viol > 1e-6:
        tally["other"] += 1
    elif abs(p - 400) < 0.05:
        tally["400"] += 1
    elif abs(p - 100) < 0.05:
        tally["100"] += 1
    elif abs(p) < 0.05:
        tally["0"] += 1
    else:
        tally["other"] += 1
print(f"{N} random starts (seed 0), SLSQP stops at: profit 400: {tally['400']}, profit 100: {tally['100']}, "
      f"profit 0: {tally['0']}, other or not converged: {tally['other']}")

# ---- 4. brute force on pool quality -------------------------------------------------------------
print("\n== 4. Brute force: LP for each fixed pool quality q on a grid ==")
qs = np.round(np.linspace(Q_LO, Q_HI, 2001), 6)
prof = np.array([-lp_fixed_q(q).fun for q in qs])
i = int(np.argmax(prof))
print(f"2001 values of q from {Q_LO:.0f} to {Q_HI:.0f}: best profit {prof[i]:.4f} at q = {qs[i]:.3f}")
for q in (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0):
    print(f"  q = {q:4.2f}: best profit with the pool at that quality {-lp_fixed_q(q).fun + 0.0:7.2f}")
loc = [j for j in range(len(qs)) if (j == 0 or prof[j] >= prof[j - 1]) and (j == len(qs) - 1 or prof[j] >= prof[j + 1])
       and prof[j] > 1e-6]
peaks = []
for j in loc:
    if not peaks or qs[j] - peaks[-1][0] > 0.05:
        peaks.append((qs[j], prof[j]))
print("local peaks of the profit-versus-q curve with positive profit: " + "; ".join(f"q={a:.3f} profit {b:.2f}" for a, b in peaks))

# ---- 5. LP relaxation (McCormick envelopes of pool flow x q) -----------------------------------
print("\n== 5. LP relaxation: replace each bilinear product by its McCormick envelope ==")
# variables: A, B, C->X, C->Y, pool->X, pool->Y, q, w_x (=pool->X * q), w_y (=pool->Y * q)
c = np.zeros(9)
c[:6] = [COST["A"], COST["B"], COST["C"] - PRICE["X"], COST["C"] - PRICE["Y"], -PRICE["X"], -PRICE["Y"]]
def row(d):
    r = np.zeros(9)
    for k, val in d.items():
        r[k] = val
    return r
A_eq = [row({0: S_A, 1: S_B, 7: -1, 8: -1}), row({0: 1, 1: 1, 4: -1, 5: -1})]
A_ub = [row({2: S_C - LIM["X"], 4: -LIM["X"], 7: 1}), row({3: S_C - LIM["Y"], 5: -LIM["Y"], 8: 1}),
        row({2: 1, 4: 1}), row({3: 1, 5: 1})]
b_ub = [0, 0, CAP["X"], CAP["Y"]]
for p, w, U in ((4, 7, CAP["X"]), (5, 8, CAP["Y"])):
    A_ub += [row({p: Q_LO, w: -1}), row({p: Q_HI, 6: U, w: -1}), row({p: -Q_HI, w: 1}), row({p: -Q_LO, 6: -U, w: 1})]
    b_ub += [0, Q_HI * U, 0, -Q_LO * U]
bounds = [(0, None)] * 4 + [(0, CAP["X"]), (0, CAP["Y"]), (Q_LO, Q_HI), (0, None), (0, None)]
rel = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[0, 0], bounds=bounds, method="highs")
print(f"LP relaxation bound: objective {rel.fun:.4f} (true optimum {m.getObjVal():.4f}); as profit {-rel.fun:.4f} against {-m.getObjVal():.4f}, "
      f"so the bound overstates profit by {-rel.fun + m.getObjVal():.4f}")
print("relaxed plan:", show(rel.x[:6], rel.x[6]), f" w_x={rel.x[7]:.2f} (pool->X*q would be {rel.x[4] * rel.x[6]:.2f})",
      f" w_y={rel.x[8]:.2f} (pool->Y*q would be {rel.x[5] * rel.x[6]:.2f})")
print(f"MINLPLib page, published dual bounds on the objective: ANTIGONE {PUBLISHED_DUAL['ANTIGONE']:.0f}; "
      f"BARON, COUENNE, GUROBI, LINDO, SCIP about {PUBLISHED_DUAL['SCIP']:.0f}")
