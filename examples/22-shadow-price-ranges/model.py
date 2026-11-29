"""Card 22 - how far a shadow price stays valid, on the shared bumping-line kit (HiGHS ranging). Follows card 1.

Manager's words: the LP says one more hour a day on bump plating is worth so much profit a day. For how many hours
(gained or lost) is that still true, which tool group takes over past that point, and would the answer be the same
on a panel line?

Setting: the shared synthetic kit `../../kits/bumping-line/line.json` (every number assumed). Products = the kit's
three products (CUP, SNB, RDL2); capacity rows = the kit's 13 tool groups. A product's hours per lot on a group add
up every visit of its route (RDL2 visits the stepper EXP six times), with the kit's setup and its PM counted in
wafers or kWh. A group's hours per day = tools x 24 h x MTBF / (MTBF + MTTR) minus its PM counted in hours, so at the
kit's start rate and mix the rows give `check_kit.utilisation` exactly. Profit per lot and the daily order ceilings
are not in the kit: they are assumed here (PROFIT, ORDERS).

Part A  LP data from the kit, and the check against the kit's own utilisation.
Part B  wafer line: plan, binding groups, shadow prices, right-hand-side, cost and order-ceiling ranges
        (highspy Highs.getRanging()).
Part C  just outside each range: re-solves past the ends; which group takes over.
Part D  panel-line variant: the same LP with per-step rules from two SavanSys cost-model papers (opened 2026-11-15)
        and assumptions marked below. Lujan 2024 Table I gives the packages per substrate.
Part E  independent checks: dual LP, basis algebra, re-solves at every range end +/- a small step (SciPy).

The LP is written in discopt (the modelling layer; one named row `hours_<group>` per tool group, the daily order
ceiling as the upper bound of each product) and exported as .mps. HiGHS reads that file for the plan, the prices and
the ranging (the file keeps MAX, so no sign flips). The card's earlier direct HiGHS build, SciPy and NumPy stay as
independent checks. A `== 검증 ==` section at the end prints one PASS or FAIL line per check; a FAIL exits non-zero.

    max   sum_j profit_j x_j
    s.t.  sum_j hours_ij x_j <= cap_i      for every tool group i   (hours_i)
          0 <= x_j <= orders_j             for every product j      (orders)
"""
import sys
import tempfile
import warnings
from fractions import Fraction
from pathlib import Path

import discopt
import discopt.modeling as dm
import highspy
import numpy as np
import scipy
from scipy.optimize import linprog

# discopt reports a default box for variables declared without a bound; every variable here has both bounds, but
# the message can still appear for the default box, so that one message is silenced; it does not change the model.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

KIT_DIR = Path(__file__).resolve().parent.parent.parent / "kits" / "bumping-line"   # ../../kits/bumping-line
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT_DIR))
import check_kit  # noqa: E402  (the kit's own validator and helpers)

INF = highspy.kHighsInf
BIG = 1e29            # HiGHS reports an unbounded range end as +-1e30 or larger
STEP = 0.01           # hours (or lots, or profit units): how far from a range end the re-solve checks go
TOL = 1e-7
LIMIT = 60.0          # seconds allowed per solver call; the card-size run takes about a second in total (all calls)
CHECK_TOL = 1e-6      # tolerance of the independent checks (as the card's earlier asserts)
KIT_TOL = 1e-12        # tolerance of the comparison with the kit's own utilisation
VS_TOL = 1e-9         # relative tolerance of the comparison between the discopt path and the direct HiGHS build
# HiGHS has no memory limit option; the time limit is set on every HiGHS call.
CHECKS = []           # (name, ok, rule) of every check, printed in the 검증 section at the end


def stop(message):
    """A solver that did not finish with an optimum never yields a printed result."""
    print("ERROR:", message)
    sys.exit(1)


def record(name, ok, rule=None):
    CHECKS.append((name, bool(ok), rule or f"tol {CHECK_TOL:g}"))

# Assumed (not in the kit): profit per lot (arbitrary units) and the lots per day customers send (order ceilings).
PROFIT = {"CUP": 110.0, "SNB": 100.0, "RDL2": 200.0}
ORDERS = {"CUP": 12.0, "SNB": 8.0, "RDL2": 7.0}

# Panel variant. Packages per substrate from Lujan (SavanSys), IMAPS 2024, Table I ("Die per Wafer/Panel - 6x6mm
# Package": 300mm 1473, 515x510mm 5929). Rules: exposure takes the same time per package (Palesko and Lujan 2016,
# III.E: "the throughput per package will be approximately the same with a panel versus a wafer since more exposures
# will be required on a panel"); inspection the same per package (assumed: it scans area); every other step the same
# time per panel (2016 III.E for sputter and plating, 2024 II for etch and plating; assumed for the rest); setup per
# lot visit unchanged; PM counted in wafers or kWh unchanged per package (assumed); tools, availability and PM in
# hours unchanged (assumed). Units: wafer-equivalent lots (packages / (1473 x 25)); profit and orders per
# wafer-equivalent lot as on the wafer line (assumed).
PKG_WAFER, PKG_PANEL = 1473, 5929
PER_PACKAGE = ("EXP", "INS")


def clean(v, nd=2):
    """Round for printing; turn -0.0 into 0.0 and an unbounded end into 'inf'."""
    if abs(v) >= BIG:
        return "inf" if v > 0 else "-inf"
    return round(float(v), nd) + 0.0


# ------------------------------------------------------------------ the LP from the kit
def lp_data(kit, ratio=1.0, per_package=PER_PACKAGE, expose=1.0):
    """Hours per lot (rows: tool groups, columns: products) and hours per day per group.
    ratio = packages per substrate relative to a 300 mm wafer (1 for the wafer line); expose = factor on the
    stepper's exposure time per package (1 = the 2016 rule; only used for the panel sensitivity)."""
    groups = [g["id"] for g in kit["tool_groups"]]
    grp = {g["id"]: g for g in kit["tool_groups"]}
    lot = kit["line"]["lot_size_wafers"]
    A = np.zeros((len(groups), len(kit["products"])))
    visits = np.zeros_like(A)
    for j, p in enumerate(kit["products"]):
        for op in kit["routes"][p["route"]]:
            g = kit["operations"][op]["tool_group"]
            i, gg = groups.index(g), grp[g]
            proc = check_kit.mean_time(kit, op) / gg["batch_max_lots"]       # a full batch counts once (kit rule)
            setup = gg["setup"]["share_of_visits"] * gg["setup"]["time_min"] if gg["setup"] else 0.0
            counted_pm = 0.0
            for item in gg["pm"]:
                if "every_wafers" in item:
                    counted_pm += lot / item["every_wafers"] * item["duration_min"]
                elif "every_kWh" in item:
                    counted_pm += lot * item["use_kWh_per_wafer"] / item["every_kWh"] * item["duration_min"]
            scale = (expose if g == "EXP" else 1.0) if g in per_package else 1.0 / ratio
            A[i, j] += proc * scale + setup / ratio + counted_pm
            visits[i, j] += 1
    cap, hours_pm = np.zeros(len(groups)), np.zeros(len(groups))
    for i, g in enumerate(groups):
        gg = grp[g]
        hours_pm[i] = sum(gg["tools"] * 24 / it["every_h"] * it["duration_min"] for it in gg["pm"] if "every_h" in it)
        cap[i] = gg["tools"] * 1440 * check_kit.availability(gg) - hours_pm[i]
    return groups, A / 60.0, cap / 60.0, visits, hours_pm / 60.0


def build(profit, H, cap, ub):
    """The LP in discopt, line by line as in the formulation: max profit.x s.t. H x <= cap, 0 <= x <= ub."""
    n, m_ = len(profit), len(cap)
    m = dm.Model("plan")
    x = m.continuous("x", shape=(n,), lb=0, ub=np.asarray(ub, float))                      # (orders)
    m.maximize(dm.sum(lambda j: float(profit[j]) * x[j], over=range(n)))                    # total profit
    for i in range(m_):
        m.subject_to(dm.sum(lambda j: float(H[i, j]) * x[j], over=range(n)) <= float(cap[i]), name=f"hours_{G[i]}")
    return m, x


def highs_on_file(m):
    """The exported .mps read and solved by HiGHS (the file keeps MAX, so duals and ranging come out in profit terms)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "plan.mps"
        m.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)
        h.readModel(str(path))
        h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    return h


def solve_highs(profit, H, cap, ub, with_discopt=False):
    """discopt model, exported, solved by HiGHS: (Highs object for ranging, profit, plan, prices).
    with_discopt=True also solves with discopt's own call and returns its result as a fifth value."""
    m, x = build(profit, H, cap, ub)
    h = highs_on_file(m)
    sol = h.getSolution()
    out = (h, h.getInfo().objective_function_value, np.array(sol.col_value), np.array(sol.row_dual))
    if not with_discopt:
        return out
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return out + ((r, x),)


def solve_direct(profit, H, cap, ub):
    """The card's earlier direct HiGHS build (minimise -profit.x), kept as an independent formulation."""
    n, m_ = len(profit), len(cap)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT)
    for j in range(n):
        h.addVar(0.0, float(ub[j]))
    h.changeColsCost(n, np.arange(n, dtype=np.int32), -np.asarray(profit, dtype=float))
    for i in range(m_):
        h.addRow(-INF, float(cap[i]), n, np.arange(n, dtype=np.int32), np.asarray(H[i], dtype=float))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"direct HiGHS build did not reach an optimum (limit {LIMIT:g} s)")
    sol = h.getSolution()
    return h, -h.getInfo().objective_function_value, np.array(sol.col_value), -np.array(sol.row_dual)


def ranging_direct(h, n, m_):
    """Ranging of the direct build, which minimises -profit: the cost range [dn, up] is [-up, -dn] in profit."""
    _, rg = h.getRanging()
    rhs = (np.array(rg.row_bound_dn.value_)[:m_], np.array(rg.row_bound_up.value_)[:m_],
           -np.array(rg.row_bound_dn.objective_)[:m_], -np.array(rg.row_bound_up.objective_)[:m_])
    cost = (-np.array(rg.col_cost_up.value_)[:n], -np.array(rg.col_cost_dn.value_)[:n])
    bound = (np.array(rg.col_bound_dn.value_)[:n], np.array(rg.col_bound_up.value_)[:n])
    return rhs, cost, bound


def solve_scipy(profit, H, cap, ub):
    r = linprog(-np.asarray(profit, float), A_ub=H, b_ub=cap, bounds=[(0, u) for u in ub], method="highs",
                options={"time_limit": LIMIT})
    if r.status != 0:
        stop(f"SciPy linprog did not reach an optimum (status {r.status}: {r.message})")
    return -r.fun, r.x, -r.ineqlin.marginals


def ranging(h, n, m_):
    """Right-hand-side ranges (with the profit at each end), cost ranges (profit sense) and bound ranges, from the
    exported MAX file: HiGHS reports them in profit terms directly. Column arrays are sliced to n entries and row
    arrays to m entries."""
    _, rg = h.getRanging()
    rhs = (np.array(rg.row_bound_dn.value_)[:m_], np.array(rg.row_bound_up.value_)[:m_],
           np.array(rg.row_bound_dn.objective_)[:m_], np.array(rg.row_bound_up.objective_)[:m_])
    cost = (np.array(rg.col_cost_dn.value_)[:n], np.array(rg.col_cost_up.value_)[:n])
    bound = (np.array(rg.col_bound_dn.value_)[:n], np.array(rg.col_bound_up.value_)[:n])
    return rhs, cost, bound


def dual_lp(profit, H, cap, ub):
    """min cap.y + ub.w  s.t.  H^T y + w >= profit, y, w >= 0 (the dual of the plan LP)."""
    m, n = H.shape
    c = np.concatenate([cap, ub])
    A = -np.hstack([H.T, np.eye(n)])
    r = linprog(c, A_ub=A, b_ub=-np.asarray(profit, float), method="highs", options={"time_limit": LIMIT})
    if r.status != 0:
        stop(f"SciPy dual LP did not reach an optimum (status {r.status}: {r.message})")
    return r.x[:m], r.x[m:], r.fun


def basis_ranges(H, cap, ub, x, rows):
    """Right-hand-side range of each binding row by basis algebra (no solver ranging).
    Basis = products strictly between 0 and their ceiling + the slack of every non-binding row. Moving cap[i] by t
    moves the basic values linearly, u(t) = u0 + t d; the range ends where one reaches 0 or its ceiling."""
    m, n = H.shape
    basic = [j for j in range(n) if TOL < x[j] < ub[j] - TOL]
    slack_rows = [i for i in range(m) if i not in rows]
    assert len(basic) == len(rows), "degenerate or not square: basis algebra does not apply"
    at_ceiling = [j for j in range(n) if x[j] >= ub[j] - TOL]
    M = np.zeros((m, m))
    M[:, :len(basic)] = H[:, basic]
    for k, i in enumerate(slack_rows):
        M[i, len(basic) + k] = 1.0
    u0 = np.linalg.solve(M, cap - H[:, at_ceiling] @ ub[at_ceiling])
    upper = np.array([ub[j] for j in basic] + [np.inf] * len(slack_rows))
    labels = [("product", j) for j in basic] + [("slack", i) for i in slack_rows]
    out = {}
    for i in rows:
        d = np.linalg.solve(M, np.eye(m)[i])
        t_hi, t_lo, why_hi, why_lo = np.inf, -np.inf, None, None
        for k in range(m):
            if d[k] > 1e-12:
                hi, lo = (upper[k] - u0[k]) / d[k], -u0[k] / d[k]
                if hi < t_hi: t_hi, why_hi = hi, (labels[k], "ceiling")
                if lo > t_lo: t_lo, why_lo = lo, (labels[k], "zero")
            elif d[k] < -1e-12:
                hi, lo = -u0[k] / d[k], (upper[k] - u0[k]) / d[k]
                if hi < t_hi: t_hi, why_hi = hi, (labels[k], "zero")
                if lo > t_lo: t_lo, why_lo = lo, (labels[k], "ceiling")
        out[i] = (cap[i] + t_lo, cap[i] + t_hi, why_lo, why_hi)
    return out, basic


def slopes(f, point, step=STEP):
    """Slope of f on the left and on the right of `point`, from four evaluations."""
    left = (f(point - step) - f(point - 2 * step)) / step
    right = (f(point + 2 * step) - f(point + step)) / step
    return left, right


def binding_rows(y):
    return [i for i in range(len(y)) if y[i] > 1e-9]


# ---------------------------------------------------------------------------------------------------------------
print(f"HiGHS {highspy.Highs().version()} (highspy), SciPy {scipy.__version__}, NumPy {np.__version__}, discopt {discopt.__version__}")
kit = check_kit.load(KIT_DIR / "line.json")
problems = check_kit.validate(kit)
if problems:
    raise SystemExit("kit check failed: " + "; ".join(problems))
print(f"kit {kit['kit']} v{kit['version']}: check_kit.validate found 0 problems")

products = [p["id"] for p in kit["products"]]
profit = np.array([PROFIT[p] for p in products])
orders = np.array([ORDERS[p] for p in products])

# ============================== Part A: LP data from the kit ===================================================
G, H, cap, visits, hours_pm = lp_data(kit)
print("\n== A. LP data from the kit (hours per lot; every visit of the route counted) ==")
print("group  tools  hours/day   CUP    SNB    RDL2   visits per lot CUP/SNB/RDL2")
grp = {g["id"]: g for g in kit["tool_groups"]}
for i, g in enumerate(G):
    print(f"  {g:4s}  {grp[g]['tools']}     {cap[i]:6.2f}    {H[i, 0]:.3f}  {H[i, 1]:.3f}  {H[i, 2]:.3f}"
          f"    {int(visits[i, 0])}/{int(visits[i, 1])}/{int(visits[i, 2])}")
share = np.array([p["share"] for p in kit["products"]])
rate = kit["line"]["start_rate_lots_per_day"]
u_kit = check_kit.utilisation(kit)
u_lp = [((H[i] @ (rate * share)) + hours_pm[i]) / (grp[g]["tools"] * 24 * check_kit.availability(grp[g]))
        for i, g in enumerate(G)]
diff = max(abs(u_lp[i] - u_kit[g][0]) for i, g in enumerate(G))
print(f"check: at the kit's {rate} lots/day and mix {'/'.join(f'{s:g}' for s in share)}, the rows give the kit's "
      f"utilisation for all {len(G)} groups (largest difference {clean(diff, 9)}); "
      f"bump plating PLB {100 * u_lp[G.index('PLB')]:.1f} %")
record("coefficient table = kit's own utilisation, all 13 groups", diff < KIT_TOL, f"tol {KIT_TOL:g}")
print("assumed: profit per lot " + ", ".join(f"{p} {PROFIT[p]:g}" for p in products)
      + "; orders (lots/day) " + ", ".join(f"{p} {ORDERS[p]:g}" for p in products))


def report(name, H, cap, show_beyond):
    """Solve, print plan, binding groups, prices and ranges; return everything for the checks."""
    h, z, x, y, (rd, xd) = solve_highs(profit, H, cap, orders, with_discopt=True)
    (rlo, rhi, zlo, zhi), (clo, chi), (blo, bhi) = ranging(h, len(products), len(G))
    rows = binding_rows(y)
    used = H @ x
    print(f"plan " + ", ".join(f"{products[j]} {clean(x[j])}" for j in range(3))
          + f" lots/day (total {clean(x.sum())}); profit {clean(z)} per day")
    print("utilisation at the plan: " + ", ".join(f"{g} {100 * used[i] / cap[i]:.1f} %" for i, g in enumerate(G)))
    print("binding groups: " + ", ".join(G[i] for i in rows))
    for i in rows:
        print(f"  {G[i]}: shadow price {clean(y[i])} per extra hour a day; holds for {clean(rlo[i])} .. {clean(rhi[i])}"
              f" h/day (now {clean(cap[i])}: may fall {clean(cap[i] - rlo[i])}, may rise {clean(rhi[i] - cap[i])});"
              f" profit at the ends {clean(zlo[i])} and {clean(zhi[i])}")
    rc = profit - H.T @ y
    print("products: profit per lot, range over which the plan stays optimal, order ceiling")
    for j in range(3):
        state = "at its order ceiling" if x[j] >= orders[j] - TOL else ("not made" if x[j] <= TOL else "in between")
        line = (f"  {products[j]}: {state}; profit {profit[j]:g}, plan unchanged for {clean(clo[j])} .. {clean(chi[j])}")
        if x[j] >= orders[j] - TOL:
            line += (f"; one more lot of orders a day is worth {clean(rc[j])}, for a ceiling of"
                     f" {clean(blo[j])} .. {clean(bhi[j])} lots/day")
        print(line)
    return dict(name=name, h=h, rd=rd, xd=xd, z=z, x=x, y=y, rows=rows, rlo=rlo, rhi=rhi, zlo=zlo, zhi=zhi, clo=clo, chi=chi, blo=blo, bhi=bhi, rc=rc, H=H, cap=cap)


def beyond(H, cap, i, hours_list):
    """Re-solve with group i at each number of hours; print plan, prices and binding groups."""
    print(f"  {G[i]} h/day  profit    CUP    SNB   RDL2   shadow prices of the binding groups")
    for hrs in hours_list:
        c = cap.copy(); c[i] = hrs
        _, zz, xx, yy = solve_highs(profit, H, c, orders)
        b = binding_rows(yy)
        prices = ", ".join(f"{G[k]} {clean(yy[k])}" for k in b) or "none (all orders met)"
        print(f"  {clean(hrs):8}  {clean(zz):8} {clean(xx[0]):6} {clean(xx[1]):6} {clean(xx[2]):6}   {prices}")


# ============================== Part B: wafer line ==============================================================
print("\n== B. Wafer line: plan and ranging (HiGHS getRanging) ==")
W = report("wafer", H, cap, True)
iP, iE, iC = G.index("PLB"), G.index("EXP"), G.index("CUR")
j2 = products.index("RDL2")
print(f"re-entry: RDL2 visits EXP {int(visits[iE, j2])} times, {clean(H[iE, j2], 3)} h per lot against "
      f"{clean(H[iE, 0], 3)} for CUP; at the prices, RDL2 pays PLB {clean(H[iP, j2] * W['y'][iP])}"
      f" + EXP {clean(H[iE, j2] * W['y'][iE])} = {clean(H[iP, j2] * W['y'][iP] + H[iE, j2] * W['y'][iE])} of its {profit[j2]:g}")

# ============================== Part C: just outside the ranges =================================================
print("\n== C. Just outside the ranges (re-solve) ==")
print("stepper EXP raised past its upper end:")
beyond(H, cap, iE, [cap[iE], W["rhi"][iE], W["rhi"][iE] + 0.5, W["rhi"][iE] + 2])
print("bump plating PLB raised past its upper end:")
beyond(H, cap, iP, [cap[iP], W["rhi"][iP], W["rhi"][iP] + 0.5, W["rhi"][iP] + 2])
print("bump plating PLB lowered past its lower end:")
beyond(H, cap, iP, [W["rlo"][iP], W["rlo"][iP] - 0.5])

# ============================== Part D: panel-line variant ======================================================
ratio = PKG_PANEL / PKG_WAFER
Gp, Hp, capp, _, _ = lp_data(kit, ratio)
print("\n== D. Panel-line variant (515 x 510 mm panel; units: wafer-equivalent lots) ==")
print(f"packages per substrate {PKG_PANEL} / {PKG_WAFER} = {clean(ratio, 3)} (Lujan 2024 Table I, 6x6 mm package)")
print("hours per wafer-equivalent lot CUP/SNB/RDL2: " + "; ".join(
    f"{g} {clean(Hp[i, 0], 3)}/{clean(Hp[i, 1], 3)}/{clean(Hp[i, 2], 3)}" for i, g in enumerate(Gp)))
P = report("panel", Hp, capp, True)
print("stepper EXP raised past its upper end:")
beyond(Hp, capp, iE, [capp[iE], P["rhi"][iE], P["rhi"][iE] + 0.5])
print("wafer line against panel line, same tools and orders:")
def side(R, i):
    if i in R["rows"]:
        return f"price {clean(R['y'][i])}, range {clean(R['rlo'][i])} .. {clean(R['rhi'][i])} h/day"
    return f"not binding (price 0), uses {clean(R['H'][i] @ R['x'])} of {clean(R['cap'][i])} h/day"
for i in sorted(set(W["rows"]) | set(P["rows"])):
    print(f"  {G[i]}: wafer {side(W, i)}; panel {side(P, i)}")
print(f"  output {clean(W['x'].sum())} against {clean(P['x'].sum())} wafer-equivalent lots/day")
EXPOSE_SHORTER = 0.9          # assumed: exposure 10 % shorter per package on the panel
_, Hs, caps, _, _ = lp_data(kit, ratio, expose=EXPOSE_SHORTER)
_, zs, xs, ys = solve_highs(profit, Hs, caps, orders)
print(f"sensitivity, exposure {clean(100 * (1 - EXPOSE_SHORTER), 0):g} % shorter per package on the panel (assumed):"
      f" plan " + ", ".join(f"{products[j]} {clean(xs[j])}" for j in range(3)) + f"; profit {clean(zs)};"
      f" binding groups: {', '.join(G[i] for i in binding_rows(ys)) or 'none (all orders met)'};"
      f" EXP uses {clean(Hs[iE] @ xs)} of {clean(caps[iE])} h/day")

# ============================== Part E: independent checks ======================================================
print("\n== E. Independent checks (SciPy linprog and NumPy; no HiGHS ranging) ==")
for name, R in (("wafer", W), ("panel", P)):
    yd, wd, zd = dual_lp(profit, R["H"], R["cap"], orders)
    print(f"{name}: dual LP objective {clean(zd)} (primal {clean(R['z'])}); largest difference in the "
          f"{len(G)} shadow prices {clean(np.abs(yd - R['y']).max(), 9)}; order values w = {np.round(wd, 2)}")
    record(f"{name}: dual LP objective = primal objective", abs(zd - R["z"]) < CHECK_TOL * R["z"], f"relative tol {CHECK_TOL:g}")
    record(f"{name}: dual LP shadow prices = HiGHS prices, all {len(G)} groups", np.abs(yd - R["y"]).max() < CHECK_TOL)
    br, basic = basis_ranges(R["H"], R["cap"], orders, R["x"], R["rows"])
    for i in R["rows"]:
        lo, hi, why_lo, why_hi = br[i]
        def what(w):
            (kind, k), event = w
            if kind == "slack":
                return f"{G[k]} becomes binding"
            return f"{products[k]} " + ("falls to 0" if event == "zero" else "reaches its order ceiling")
        print(f"  basis algebra {G[i]}: {clean(lo)} .. {clean(hi)} (HiGHS {clean(R['rlo'][i])} .. {clean(R['rhi'][i])});"
              f" lower end: {what(why_lo)}; upper end: {what(why_hi)}")
        record(f"{name}: basis algebra {G[i]}: both range ends = HiGHS ranging",
               abs(lo - R["rlo"][i]) < CHECK_TOL and abs(hi - R["rhi"][i]) < CHECK_TOL)
    for i in R["rows"]:
        def f(v, i=i, R=R):
            c = R["cap"].copy(); c[i] = v
            return solve_scipy(profit, R["H"], c, orders)[0]
        for end, label in ((R["rlo"][i], "lower"), (R["rhi"][i], "upper")):
            left, right = slopes(f, end)
            inside, outside = (right, left) if label == "lower" else (left, right)
            print(f"  re-solve {G[i]} {label} end {clean(end)} +/- {STEP:g} h: slope inside {clean(inside)},"
                  f" outside {clean(outside)}")
            record(f"{name}: re-solve {G[i]} {label} end: slope inside = shadow price, outside differs",
                   abs(inside - R["y"][i]) < CHECK_TOL and abs(inside - outside) > 1e-3, f"slope tol {CHECK_TOL:g}, outside differs by more than 1e-3")
    for j in range(3):
        for end, label, sgn in ((R["clo"][j], "lower", -1), (R["chi"][j], "upper", 1)):
            if abs(end) >= BIG:
                continue
            plans = []
            for side in (-sgn, sgn):                       # first just inside the range, then just outside
                p2 = profit.copy(); p2[j] = end + side * STEP
                plans.append(solve_scipy(p2, R["H"], R["cap"], orders)[1])
            same_in, same_out = np.allclose(plans[0], R["x"], atol=CHECK_TOL), np.allclose(plans[1], R["x"], atol=CHECK_TOL)
            print(f"  re-solve {products[j]} profit {label} end {clean(end)} +/- {STEP:g}: plan unchanged inside"
                  f" = {same_in}, outside = {same_out}")
            record(f"{name}: re-solve {products[j]} profit {label} end: plan unchanged inside, changed outside",
                   same_in and not same_out, f"plan tol {CHECK_TOL:g}")
    for j in range(3):
        if R["x"][j] < orders[j] - TOL:
            continue
        def g(v, j=j, R=R):
            o = orders.copy(); o[j] = v
            return solve_scipy(profit, R["H"], R["cap"], o)[0]
        for end, label in ((R["blo"][j], "lower"), (R["bhi"][j], "upper")):
            left, right = slopes(g, end)
            inside, outside = (right, left) if label == "lower" else (left, right)
            print(f"  re-solve {products[j]} order ceiling {label} end {clean(end)} +/- {STEP:g} lot: slope inside"
                  f" {clean(inside)} (= order value {clean(R['rc'][j])}), outside {clean(outside)}")
            record(f"{name}: re-solve {products[j]} order ceiling {label} end: slope inside = order value, outside differs",
                   abs(inside - R["rc"][j]) < CHECK_TOL and abs(inside - outside) > 1e-3, f"slope tol {CHECK_TOL:g}, outside differs by more than 1e-3")

# Reduced case for the hand derivation in VERIFY.md: SNB fixed at its ceiling, rows PLB, EXP and CUR only.
print("reduced case (SNB at 8; rows PLB, EXP, CUR; hours per lot as in part A):")
for i in (iP, iE, iC):
    print(f"  {G[i]}: {H[i, 0]:.4f} CUP + {H[i, 1]:.4f} SNB + {H[i, 2]:.4f} RDL2 <= {cap[i]:.4f}")


# ============================== Hand derivation (reduced case, exact fractions, minutes per day) =================
a1C, a1R = Fraction(712, 10), Fraction(592, 10)           # bump plating min/lot: CUP 66 + 4 + 1.2, RDL2 54 + 5.2
a2C, a2R = Fraction(115, 2), Fraction(315)                # stepper min/lot: CUP 50 + 7.5, RDL2 3 x 40 + 3 x 50 + 6 x 7.5
cP = 1440 * Fraction(50, 53)
cE = 2 * 1440 * Fraction(100, 103) - 2 * Fraction(24, 336) * 240
b1, b2 = cP - a1R * 8, cE - a2C * 8
det = a1C * a2R - a1R * a2C
C_hand, R_hand = (a2R * b1 - a1R * b2) / det, (a1C * b2 - a2C * b1) / det
yP, yE = 60 * (110 * a2R - a2C * 200) / det, 60 * (a1C * 200 - a1R * 110) / det

# ============================== Cross-checks of the discopt path against the direct HiGHS build =================
for R in (W, P):
    hd, zdir, xdir, ydir = solve_direct(profit, R["H"], R["cap"], orders)
    (dlo, dhi, dzlo, dzhi), (dclo, dchi), (dblo, dbhi) = ranging_direct(hd, len(products), len(G))
    R["direct"] = dict(z=zdir, x=xdir, y=ydir, rlo=dlo, rhi=dhi, zlo=dzlo, zhi=dzhi, clo=dclo, chi=dchi, blo=dblo, bhi=dbhi)

# ------------------------------------------------------------------ 검증 -----------------------------------------
print("\n== 검증 ==")
close = lambda a, b, tol=VS_TOL: bool(np.all(np.abs(np.asarray(a, float) - np.asarray(b, float)) <= tol * (1 + np.abs(np.asarray(b, float)))))
for R in (W, P):
    name, d, rd, xd = R["name"], R["direct"], R["rd"], R["xd"]
    pr = np.array([rd.constraint_duals[f"hours_{g}"] for g in G], float).ravel() + 0.0
    record(f"{name}: plan feasible (13 rows, 0 <= x <= orders)",
           bool(np.all(R["H"] @ R["x"] <= R["cap"] + TOL) and np.all(R["x"] >= -TOL) and np.all(R["x"] <= orders + TOL)), f"tol {TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: profit", close(rd.objective, R["z"]), f"tol {VS_TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: plan, every product", close(np.asarray(rd.value(xd)), R["x"]), f"tol {VS_TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: shadow prices, all {len(G)} groups", close(pr, R["y"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: profit", close(d["z"], R["z"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: plan, every product", close(d["x"], R["x"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: shadow prices, all {len(G)} groups", close(d["y"], R["y"]), f"tol {VS_TOL:g}")
    b = R["rows"]
    record(f"{name}: direct HiGHS build: right-hand-side ranges and profit at the ends, binding groups",
           close(d["rlo"][b], R["rlo"][b]) and close(d["rhi"][b], R["rhi"][b]) and close(d["zlo"][b], R["zlo"][b]) and close(d["zhi"][b], R["zhi"][b]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: right-hand-side ranges, all {len(G)} groups", close(d["rlo"], R["rlo"]) and close(d["rhi"], R["rhi"]), f"tol {VS_TOL:g}")
    fin = lambda a: np.where(np.abs(a) >= BIG, np.sign(a) * BIG, a)
    record(f"{name}: direct HiGHS build: cost ranges, every product", close(fin(d["clo"]), fin(R["clo"])) and close(fin(d["chi"]), fin(R["chi"])), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: order-ceiling ranges, every product", close(fin(d["blo"]), fin(R["blo"])) and close(fin(d["bhi"]), fin(R["bhi"])), f"tol {VS_TOL:g}")
sp = solve_scipy(profit, W["H"], W["cap"], orders)
record("wafer: SciPy linprog: profit, plan (every product), shadow prices (all groups)",
       close(sp[0], W["z"], CHECK_TOL) and close(sp[1], W["x"], CHECK_TOL) and close(sp[2], W["y"], CHECK_TOL), f"tol {CHECK_TOL:g}")
record("hand derivation, reduced case (exact fractions): CUP and RDL2 lots/day = plan",
       close([float(C_hand), float(R_hand)], [W["x"][0], W["x"][2]], CHECK_TOL), f"tol {CHECK_TOL:g}")
record("hand derivation, reduced case: prices of PLB and EXP per hour = HiGHS prices",
       close([float(yP), float(yE)], [W["y"][iP], W["y"][iE]], CHECK_TOL), f"tol {CHECK_TOL:g}")
failed = []
for name, ok, rule in CHECKS:
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule})")
    if not ok:
        failed.append(name)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
