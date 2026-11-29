"""Card 25 - when to stop the bump-plating tool for its anode and filter change while lots wait in the
descum -> plating q-time zone (MDP, value iteration).

Manager's words: the anode and filter of the bump-plating tool must be changed every 1500 wafers; the PM plan allows
it up to 300 wafers early and keeps the next due point where it was planned. The change stops plating for 4 hours.
Lots that leave descum must start plating within 8 hours or be re-descummed, and descum is held once 6 lots wait in
the zone (the safety-WIP rule). Inside the window, when should plating stop, given the zone and the descum tool?

Setting: the shared synthetic kit `../../kits/bumping-line/line.json` (every number assumed): tool groups DSC and PLB,
q-time window Q2 with its WIP cap, and PLB's "anode and filter change". `check_kit.validate` runs on it first.
Method source (not the setting): Geurtsen, Adan, Atan, "Dynamic Scheduling of Maintenance by a Reinforcement Learning
Approach - A Semiconductor Simulation Study", Proc. 2022 Winter Simulation Conference, pp. 3110-3121,
DOI 10.1109/WSC57314.2022.10015402, https://pure.tue.nl/ws/files/268931701/pdf.pdf (licence TAVERNE): two machines and
one buffer, a flexibility window, long-run average reward, value iteration. Section F reruns the paper's own toy
problem (its numbers) as the method check.
Kept from the paper: equal machine speeds (one lot per step each), exponential up and down times turned into per-step
end probabilities, blocked descum output is lost, "reading A" (a PM chosen in a step stops plating from that step on
and absorbs a plating stop under way), plating restarts as from "up".
Added here: a q-time term. A PM of D steps started with x lots in the zone makes each of them wait at least x + D steps
(at most one lot enters per step, and the zone is first in, first out), so if x + D > Q all x need re-descum. Each such
lot costs W lots of output in the reward. This count is a lower bound; the Monte Carlo counts every expiry.
"""
import itertools
import math
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import highspy
import numpy as np
import scipy
import scipy.sparse as sp
import scipy.sparse.linalg as spl

KIT_DIR = Path(__file__).resolve().parent.parent.parent / "kits" / "bumping-line"   # ../../kits/bumping-line
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT_DIR))
import check_kit  # noqa: E402  (the kit's own validator and helpers)

UP, DOWN = 0, 1
LIMIT_S = 600.0                       # time limit (s) for one value iteration and for the HiGHS LP; the card-size solves take seconds
EPS = 1e-4                            # "The tolerance in the VI algorithm ... is set to 0.01%" (paper p. 3117)
W_MAIN, W_ALT = 1.0, (0.0, 5.0)       # lots of output charged per re-descum lot (assumed); 0 = the paper's objective
# The paper's toy problem (sec. 4.1): 20 products/s x 200 s per step; end probabilities 0.26/0.74 and 0.15/0.85
UNIT = 20 * 200
PAPER_T1 = np.array([[0.74, 0.26], [0.74, 0.26]])
PAPER_T2 = np.array([[0.85, 0.15], [0.85, 0.15]])
GRID_K = dict(P=[100, 120, 140, 160, 180, 200], F=[40, 60, 80], b=[12, 16, 20, 24, 28, 32, 36, 40])   # Table 1, k
GRID_D = [600, 1200, 1800, 2400, 3000, 3600]                       # Table 1, d (read as seconds)
FIG6 = (200, 80, 40, 3000)                                         # Figure 6: p=200k, f=80k, b=40k, d=3000
TABLE2 = {"min": (0.002, 5.701, 2.620, 2.274, -23.065), "mean": (1.129, 0.937, -31.875, -7.928, -56.158),
          "max": (3.318, -3.112, -82.143, -37.238, -90.225)}       # Table 2, p. 3118
COLS = ("throughput", "buffer", "buffer start", "buffer during", "window")


def stop(message):
    """A solve that did not finish prints no partial result: report and exit with status 1."""
    print("ERROR:", message, flush=True)
    sys.exit(1)


def two_state(mtbf_steps, mttr_steps):
    """Per-step transition matrix of an up/down machine with exponential up and down times (the paper's rule):
    an up state ends within one step w.p. 1 - exp(-1/MTBF), a down state w.p. 1 - exp(-1/MTTR)."""
    pu, pd = 1 - math.exp(-1 / mtbf_steps), 1 - math.exp(-1 / mttr_steps)
    return np.array([[1 - pu, pu], [pd, 1 - pd]])


def segment(kit):
    """The descum -> bump plating pair of the kit in steps of one mean plating lot (the paper's step is
    'the time step t multiplied by the machine speed')."""
    problems = check_kit.validate(kit)
    if problems:
        raise SystemExit("kit check failed: " + "; ".join(problems))
    g = {x["id"]: x for x in kit["tool_groups"]}
    win = next(w for w in kit["qtime_windows"] if w["id"] == "Q2")
    v, t = check_kit.visits(kit)
    step = t["PLB"] / v["PLB"]                                    # visit-weighted mean bump-plating time per lot
    pm = next(p for p in g["PLB"]["pm"] if p["name"] == "anode and filter change")
    lot = kit["line"]["lot_size_wafers"]
    whole = lambda a, b: int(a // b) if a % b == 0 else sys.exit(f"{a} is not a whole number of {b}")
    T = lambda gid: two_state(g[gid]["availability"]["mtbf_h"] * 60 / step, g[gid]["availability"]["mttr_h"] * 60 / step)
    return dict(step=step, P=whole(pm["every_wafers"], lot), F=whole(pm["early_window_wafers"], lot),
                B=win["wip_cap_lots"], D=whole(pm["duration_min"], step), Q=whole(win["max_wait_min"], step),
                T1=T("DSC"), T2=T("PLB"), per_day=1440 / step, lot=lot)


def flow(x, a1, a2, B, on):
    """One step: plating takes one lot (from the zone, or straight from descum if the zone is empty) when it is up
    and not in PM; descum makes one lot when it is up, unless the zone is at its cap and plating takes nothing."""
    m2 = on and a2 == UP and (x > 0 or a1 == UP)
    m1 = a1 == UP and (x < B or m2)
    return int(m1), int(m2)


def build(P, F, B, D, T1, T2, Q=None, clock=False, run_first=False):
    """States (n left to the limit, zone x, M1, M2) plus PM states (steps left r, n, x, M1). Actions: continue, or
    PM (allowed when n <= F, forced at n = 0; the next limit stays as planned). clock=True counts n down every step
    (the time-based rule). run_first=True is reading B: a PM chosen at n >= 1 starts after this step has run.
    pen = lots in the zone when the PM starts if x + D > Q (they wait at least x + D steps), else 0."""
    N, W, rf = P + F, B + 1, int(run_first)
    nprod = (N + 1) * W * 4
    S = nprod + (D - 1 + rf) * (F + 1 + rf) * W * 2
    prod = lambda n, x, a1, a2: ((n * W + x) * 2 + a1) * 2 + a2
    cln = lambda r, n, x, a1: nprod + (((r - 1) * (F + 1 + rf) + n - P + rf) * W + x) * 2 + a1
    C, M = [], []
    rew, rewP, pen, xs, ns = np.zeros(S), np.zeros(S), np.zeros(S), np.zeros(S, int), np.zeros(S, int)
    canC, canP = np.ones(S, bool), np.zeros(S, bool)
    late = lambda x: x if Q is not None and x + D > Q else 0

    def pm_step(out, s, n, x2, a1, r_left):                 # plating is in PM during this step
        for b1 in (UP, DOWN):
            if r_left > 0:
                out.append((s, cln(r_left, n, x2, b1), T1[a1, b1]))
            else:                                           # PM done: plating restarts as from "up"
                out += [(s, prod(n, x2, b1, b2), T1[a1, b1] * T2[UP, b2]) for b2 in (UP, DOWN)]

    for n, x, a1, a2 in itertools.product(range(N + 1), range(W), (UP, DOWN), (UP, DOWN)):
        s = prod(n, x, a1, a2)
        xs[s], ns[s] = x, n
        if n <= F:
            canP[s] = True
            if run_first and n >= 1:
                m1, m2 = flow(x, a1, a2, B, True)
                rewP[s], pen[s] = m2, late(x + m1 - m2)
                M += [(s, cln(D, n - m2 + P, x + m1 - m2, b1), T1[a1, b1]) for b1 in (UP, DOWN)]
            else:
                pen[s] = late(x)
                pm_step(M, s, n + P, x + flow(x, a1, a2, B, False)[0], a1, D - 1)
        if n == 0:
            canC[s] = False
            continue
        m1, m2 = flow(x, a1, a2, B, True)
        rew[s] = m2
        n2 = n - 1 if clock else n - m2
        C += [(s, prod(n2, x + m1 - m2, b1, b2), T1[a1, b1] * T2[a2, b2]) for b1 in (UP, DOWN) for b2 in (UP, DOWN)]
    for r, n, x, a1 in itertools.product(range(1, D + rf), range(P - rf, N + 1), range(W), (UP, DOWN)):
        s = cln(r, n, x, a1)
        xs[s], ns[s] = x, n
        pm_step(C, s, n, x + flow(x, a1, UP, B, False)[0], a1, r - 1)
    mat = lambda t: sp.csr_matrix(([p for _, _, p in t], ([i for i, _, _ in t], [j for _, j, _ in t])), shape=(S, S))
    return dict(PC=mat(C), PM=mat(M), r=rew, rP=rewP, pen=pen, x=xs, n=ns, canC=canC, canP=canP, nprod=nprod,
                P=P, F=F, B=B, D=D, Q=Q, rf=rf)


def value_iteration(m, w=0.0):
    """Tijms' value iteration for the long-run average reward (the paper's Algorithm 1): stop when the bounds
    min and max of V_n - V_{n-1} are within EPS of each other (relative). Reward: lots plated - w x pen."""
    A = sp.vstack([m["PC"], m["PM"]]).tocsr()
    S, V = len(m["r"]), np.zeros(len(m["r"]))
    rP = m["rP"] - w * m["pen"]
    t0 = time.time()
    for it in range(1, 10**6):
        if it % 500 == 0 and time.time() - t0 > LIMIT_S:
            stop(f"value iteration did not converge within {LIMIT_S:g} s ({it} iterations)")
        Q = A @ V
        QC, QP = Q[:S] + m["r"], Q[S:] + rP
        clean = m["canP"] & (~m["canC"] | (QP > QC))
        Vn = np.where(clean, QP, QC)
        lo, hi = (Vn - V).min(), (Vn - V).max()
        V = Vn - Vn[0]
        if hi - lo <= EPS * lo:
            return clean, lo, hi, it
    stop("value iteration did not converge within 1000000 iterations")


def chain(m, clean, w=0.0):
    Pm = sp.diags((~clean).astype(float)) @ m["PC"] + sp.diags(clean.astype(float)) @ m["PM"]
    return Pm.tocsr(), m["r"] * ~clean + (m["rP"] - w * m["pen"]) * clean


def stationary(Pm):
    S = Pm.shape[0]
    A = sp.vstack([sp.csr_matrix(np.ones((1, S))), (Pm.T - sp.identity(S)).tocsr()[1:]]).tocsc()
    b = np.zeros(S)
    b[0] = 1.0
    return spl.spsolve(A, b)


def evaluate(m, clean):
    """Exact long-run figures of a policy from its stationary distribution (per step)."""
    Pm, r = chain(m, clean)
    pi = stationary(Pm)
    start = clean & m["canP"]                                   # a PM is chosen in this step
    during = (np.arange(len(r)) >= m["nprod"]) | (start & ((m["n"] == 0) | (m["rf"] == 0)))
    w = lambda mask, v: (pi[mask] @ v[mask]) / pi[mask].sum()
    return dict(th=pi @ r, pen=pi @ (m["pen"] * start), buf=pi @ m["x"], start=w(start, m["x"]),
                during=w(during, m["x"]), n_at=w(start, m["n"]), pms=pi[start].sum(),
                at_limit=pi[start & (m["n"] == 0)].sum() / pi[start].sum(), pi=pi)


def policy_iteration(m, clean, w=0.0):
    """Howard's policy iteration (second method): solve g + h = r + P h with h[0] = 0, improve, repeat."""
    S = len(m["r"])
    rP = m["rP"] - w * m["pen"]
    for it in range(1, 100):
        Pm, r = chain(m, clean, w)
        A = sp.hstack([sp.csc_matrix(np.ones((S, 1))), (sp.identity(S) - Pm).tocsc()[:, 1:]]).tocsc()
        z = spl.spsolve(A, r)
        g, h = z[0], np.concatenate([[0.0], z[1:]])
        QC, QP = m["r"] + m["PC"] @ h, rP + m["PM"] @ h
        new = np.where(QP > QC + 1e-9, True, np.where(QC > QP + 1e-9, False, clean))
        new = m["canP"] & (~m["canC"] | new)
        if (new == clean).all():
            return clean, g, it
        clean = new
    stop("policy iteration did not settle within 99 iterations")


def lp_highs(m, w=0.0):
    """Third method: the LP of the average-reward MDP over state-action frequencies, solved by HiGHS."""
    S = len(m["r"])
    win = np.flatnonzero(m["canP"] & m["canC"])
    forced = ~m["canC"]
    C = (m["PC"] + sp.diags(forced.astype(float)) @ m["PM"]).tocsr()        # with the forced PM rows
    E = sp.csr_matrix((np.ones(len(win)), (win, np.arange(len(win)))), shape=(S, len(win)))
    A = sp.vstack([sp.hstack([sp.identity(S) - C.T, E - m["PM"][win].T]),
                   sp.csr_matrix(np.ones((1, S + len(win))))]).tocsc()
    rhs = np.zeros(S + 1)
    rhs[-1] = 1.0
    rP = m["rP"] - w * m["pen"]
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT_S)        # HiGHS has no memory option; scipy's sparse direct solve has neither option
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = A.shape[1], A.shape[0]
    lp.col_cost_ = -np.concatenate([np.where(forced, rP, m["r"]), rP[win]])
    lp.col_lower_, lp.col_upper_ = np.zeros(A.shape[1]), np.full(A.shape[1], highspy.kHighsInf)
    lp.row_lower_, lp.row_upper_ = rhs, rhs
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    h.passModel(lp)
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS did not reach an optimum (limit {LIMIT_S:g} s)")
    y = np.array(h.getSolution().col_value)
    return -h.getInfo().objective_function_value, win, y[win] > 1e-9, y[S:] > 1e-9


def rules(m):
    """The simple rules, as policies on the same states."""
    prod, n, x = np.arange(len(m["r"])) < m["nprod"], m["n"], m["x"]
    win = prod & (n <= m["F"])
    out = {"fixed": prod & (n == 0),                                      # PM exactly at the limit
           "empty": win & ((n == 0) | (x == 0))}                          # in the window, when the zone is empty
    if m["Q"] is not None:
        out["qtime"] = win & ((n == 0) | (x + m["D"] <= m["Q"]))          # in the window, when no lot would expire
    return out


def no_pm(B, T1, T2):
    """Output per step of the same two machines with no PM at all (the upper bound)."""
    W = B + 1
    idx = lambda x, a1, a2: (x * 2 + a1) * 2 + a2
    Pm, r = np.zeros((4 * W, 4 * W)), np.zeros(4 * W)
    for x, a1, a2 in itertools.product(range(W), (UP, DOWN), (UP, DOWN)):
        m1, m2 = flow(x, a1, a2, B, True)
        r[idx(x, a1, a2)] = m2
        for b1, b2 in itertools.product((UP, DOWN), (UP, DOWN)):
            Pm[idx(x, a1, a2), idx(x + m1 - m2, b1, b2)] += T1[a1, b1] * T2[a2, b2]
    return stationary(sp.csr_matrix(Pm)) @ r


def simulate(seg, clean, reps=400, length=20000, burn=2000, seed=15):
    """Monte Carlo of the pair (reading A) with its own step code, not the matrices. It follows every lot through
    the zone (first in, first out) and counts the lots that start plating more than Q steps after descum, by kind:
    0 the rest (they met a plating stop), 1 in the zone at a PM start with x + D <= Q, 2 in the zone when a PM
    started with x + D > Q (the bound says all of these expire), 3 entered the zone during a PM. Per step after
    the warm-up."""
    P, F, B, D, Q = seg["P"], seg["F"], seg["B"], seg["D"], seg["Q"]
    pu1, pd1, pu2, pd2 = seg["T1"][UP, DOWN], seg["T1"][DOWN, UP], seg["T2"][UP, DOWN], seg["T2"][DOWN, UP]
    table = clean[: (F + 1) * (B + 1) * 4].reshape(F + 1, B + 1, 2, 2)    # decision per (n, x, M1, M2) in the window
    rng = np.random.default_rng(seed)
    rows = np.arange(reps)
    x, a1, a2, rem, head = (np.zeros(reps, int) for _ in range(5))
    n = np.full(reps, P)
    ent, kind = np.zeros((reps, B), int), np.zeros((reps, B), int)        # entry step and kind of each zone slot
    made, proxy, pms = np.zeros(reps), np.zeros(reps), np.zeros(reps)
    expired, kept = np.zeros((reps, 4)), np.zeros(reps)                   # kept: kind-2 lots plated in time
    for t in range(burn + length):
        on = t >= burn
        u1, u2 = rng.random(reps), rng.random(reps)
        start = (rem == 0) & (n <= F) & table[np.minimum(n, F), x, a1, a2]
        late = start & (x + D > Q)
        for k in range(B):                                                # mark the lots in the zone at a PM start
            sel = start & (k < x)
            kind[rows[sel], (head[sel] + k) % B] = np.where(late[sel], 2, np.maximum(kind[rows[sel], (head[sel] + k) % B], 1))
        proxy += on * late * x
        pms += on * start
        rem, n = np.where(start, D, rem), np.where(start, n + P, n)
        busy = rem > 0
        m2 = ~busy & (a2 == UP) & ((x > 0) | (a1 == UP))
        m1 = (a1 == UP) & ((x < B) | m2)
        pop = m2 & (x > 0)
        wait = t - ent[rows, head]
        k_pop = kind[rows, head]
        for j in range(4):
            expired[:, j] += on * (pop & (wait > Q) & (k_pop == j))
        kept += on * (pop & (wait <= Q) & (k_pop == 2))
        head, x = np.where(pop, (head + 1) % B, head), x - pop
        push = m1 & ~(m2 & ~pop)                                          # not passed straight to plating
        pos = (head + x) % B
        ent[rows[push], pos[push]] = t
        kind[rows[push], pos[push]] = np.where(busy[push], 3, 0)
        x = x + push
        n = n - m2
        made += on * m2
        rem = np.where(busy, rem - 1, rem)
        a1 = np.where(a1 == UP, u1 < pu1, u1 >= pd1).astype(int)
        a2 = np.where(busy & (rem == 0), u2 < pu2, np.where(busy, a2, np.where(a2 == UP, u2 < pu2, u2 >= pd2))).astype(int)
    return dict(th=made / length, proxy=proxy / length, pms=pms / length, exp=expired / length, kept=kept.sum())


def ci(v):
    return v.mean(), 1.96 * v.std(ddof=1) / np.sqrt(len(v))


def runs(mask, lab):
    """One policy panel in words: for lots to the limit 1..F, the zone levels (lab) at which to start the PM."""
    def say(row):
        hit = np.flatnonzero(row)
        if hit.size == 0:
            return "never"
        if hit.size == len(row):
            return "always"
        if hit.size == hit.max() + 1:
            return f"zone <= {lab[hit.max()]}"
        return f"zone in {[int(lab[i]) for i in hit]}"
    words = [say(mask[n]) for n in range(mask.shape[0])]
    out, first = [], 0
    for n in range(1, len(words) + 1):
        if n == len(words) or words[n] != words[first]:
            out.append(f"{first + 1}~{n}: {words[first]}" if n > first + 1 else f"{n}: {words[first]}")
            first = n
    return "; ".join(out)


def show_policy(clean, P, F, B):
    c = clean[: (P + F + 1) * (B + 1) * 4].reshape(P + F + 1, B + 1, 2, 2)[1:F + 1]
    lab = list(range(B + 1))
    panels = (("U-U", c[:, :, UP, UP], 0), ("U-D", c[:, :B, UP, DOWN], 0), ("B-D (zone full)", c[:, B:, UP, DOWN], B),
              ("D-D", c[:, :, DOWN, DOWN], 0), ("D-U (zone > 0)", c[:, 1:, DOWN, UP], 1),
              ("D-S (zone 0)", c[:, :1, DOWN, UP], 0))
    print("policy (descum-plating), lots to the limit -> when to start the PM (zone in lots):")
    for name, mask, off in panels:
        print(f"  {name:16s} {runs(mask, lab[off:])}")


# ---- the paper's toy problem (method check) ----
def steps(key):
    Pk, Fk, bk, d = key
    return Pk * 1000 // UNIT, Fk * 1000 // UNIT, bk * 1000 // UNIT, d // 200


def instance(key, run_first=False):
    m = build(*steps(key), PAPER_T1, PAPER_T2, run_first=run_first)
    vi, lo, hi, iters = value_iteration(m)
    out = {"key": key, "S": len(m["r"]), "iters": iters, "lo": lo, "hi": hi, "vi": evaluate(m, vi), "clean": vi}
    pol, g_pi, pi_it = policy_iteration(m, rules(m)["fixed"])
    seen = (out["vi"]["pi"] > 1e-12) & m["canP"] & m["canC"]
    out.update(g_pi=g_pi, pi_iters=pi_it, differ=int((pol != vi)[seen].sum()), fixed=evaluate(m, rules(m)["fixed"]))
    for k in ("vi", "fixed"):
        out[k].pop("pi", None)
    return out


def pct(a, b):
    return 100 * (a / b - 1)


def table2(res):
    rel = lambda r, k: pct(r["vi"][k], r["fixed"][k])
    rows = np.array([(pct(r["vi"]["th"], r["fixed"]["th"]), rel(r, "buf"), rel(r, "start"), rel(r, "during"),
                      -100 * r["vi"]["n_at"] / steps(r["key"])[1]) for r in res])
    print(f"instances {len(res)} (paper: 863); example mean [smallest, largest] | paper Mean, Minimum row, Maximum row")
    for j, name in enumerate(COLS):
        print(f"  {name:14s} {rows[:, j].mean():8.3f} [{rows[:, j].min():8.3f}, {rows[:, j].max():8.3f}] | "
              f"{TABLE2['mean'][j]:8.3f} {TABLE2['min'][j]:8.3f} {TABLE2['max'][j]:8.3f}")
    print(f"  instances above 3.318 %: {(rows[:, 0] > 3.318).sum()}")


def pi_check(res):
    gap = np.array([abs(r["g_pi"] - r["vi"]["th"]) / r["g_pi"] for r in res])
    inside = sum(r["lo"] - 1e-12 <= r["g_pi"] <= r["hi"] + 1e-12 for r in res)
    print(f"PI optimum inside the VI bounds: {inside} of {len(res)}; max relative gap VI policy vs PI {gap.max():.1e}; "
          f"instances where PI and VI choose differently in a visited state: {sum(r['differ'] > 0 for r in res)}")


if __name__ == "__main__":
    print(f"numpy {np.__version__}, scipy {scipy.__version__}, HiGHS {highspy.Highs().version()} (highspy)")
    kit = check_kit.load(KIT_DIR / "line.json")
    seg = segment(kit)
    P, F, B, D, Q, day = seg["P"], seg["F"], seg["B"], seg["D"], seg["Q"], seg["per_day"]
    T1, T2 = seg["T1"], seg["T2"]

    print("\n== A. The kit's descum -> bump plating segment (kit check passed) ==")
    print(f"step = mean bump-plating time per lot {seg['step']:g} min; PM every {P} lots, window {F} lots early, "
          f"PM {D} steps; q-time {Q} steps; zone cap {B} lots")
    print(f"per-step end probabilities: descum up {T1[UP, DOWN]:.4f}, down {T1[DOWN, UP]:.4f}; "
          f"plating up {T2[UP, DOWN]:.4f}, down {T2[DOWN, UP]:.4f}")
    print(f"mean up / down in the model (1 / end probability, h): descum {1 / T1[UP, DOWN]:.1f} / {1 / T1[DOWN, UP]:.2f}, "
          f"plating {1 / T2[UP, DOWN]:.1f} / {1 / T2[DOWN, UP]:.2f}")
    print(f"PM start counted late when zone + {D} > {Q}, i.e. zone >= {Q - D + 1} lots")

    m = build(P, F, B, D, T1, T2, Q=Q)
    mt = build(P, F, B, D, T1, T2, Q=Q, clock=True)
    pol = {}
    for w in (W_MAIN,) + W_ALT:
        pol[w] = value_iteration(m, w)
    clean, lo, hi, iters = pol[W_MAIN]
    print(f"states {len(m['r'])}; VI (W = {W_MAIN:g}) iterations {iters}, bounds on the best reward [{lo:.6f}, {hi:.6f}]")

    print("\n== B. Policy with the q-time term: when to stop plating ==")
    print("W = 1:")
    show_policy(clean, P, F, B)
    print("W = 5:")
    show_policy(pol[5.0][0], P, F, B)

    print("\n== C. Manager view: each rule, exact long-run figures per day ==")
    ev = {"time": evaluate(mt, rules(mt)["fixed"])}
    ev.update({k: evaluate(m, c) for k, c in rules(m).items()})
    ev.update({f"vi{w:g}": evaluate(m, pol[w][0]) for w in (0.0, W_MAIN, 5.0)})
    names = (("time", "every 60 h of clock"), ("fixed", "at the limit"), ("empty", "window, zone empty"),
             ("qtime", f"window, zone <= {Q - D}"), ("vi0", "VI, W = 0"), ("vi1", "VI, W = 1"), ("vi5", "VI, W = 5"))
    base = ev["fixed"]["th"]
    for k, txt in names:
        e = ev[k]
        print(f"  {txt:22s} {day * e['th']:.3f} lots/day ({pct(e['th'], base):+.3f} %), late lots {day * e['pen']:.3f}/day, "
              f"zone at PM start {e['start']:.3f}, PMs at the limit {100 * e['at_limit']:.1f} %")
    print(f"  no PM (upper bound)    {day * no_pm(B, T1, T2):.3f} lots/day")

    print("\n== D. Checks: policy iteration, HiGHS LP, reading B ==")
    dchk = {}
    for w in (W_MAIN,) + W_ALT:
        c, lo_w, hi_w, _ = pol[w]
        p_pi, g_pi, it = policy_iteration(m, rules(m)["fixed"], w)
        e = evaluate(m, c)
        g_lp, win, used_c, used_p = lp_highs(m, w)
        seen = (e["pi"] > 1e-12) & m["canP"] & m["canC"]
        same = (c[win] & used_p & ~used_c).sum() + (~c[win] & used_c & ~used_p).sum()
        dchk[w] = dict(p_pi=p_pi, g_pi=g_pi, g_lp=g_lp, same=same, used_c=used_c, used_p=used_p, e=e, seen=seen)
        print(f"  W = {w:g}: VI policy {e['th'] - w * e['pen']:.6f} in [{lo_w:.6f}, {hi_w:.6f}], PI {g_pi:.6f} "
              f"({it} iterations, {int((p_pi != c)[seen].sum())} visited states differ), LP {g_lp:.6f} "
              f"({(used_c | used_p).sum()} window states used, same action as VI {same})")
    mb = build(P, F, B, D, T1, T2, Q=Q, run_first=True)
    cb = value_iteration(mb, W_MAIN)[0]
    eb, fb = evaluate(mb, cb), evaluate(mb, rules(mb)["fixed"])
    print(f"  reading B, W = 1: at the limit {day * fb['th']:.3f} lots/day and {day * fb['pen']:.3f} late, "
          f"VI {day * eb['th']:.3f} ({pct(eb['th'], fb['th']):+.3f} %) and {day * eb['pen']:.3f} late")

    print("\n== E. Monte Carlo of the pair with lot ages, own step code, 400 runs x 20000 steps after 2000 warm-up ==")
    mc = {}
    for k, txt in (("fixed", "at the limit"), ("qtime", f"window, zone <= {Q - D}"), ("vi1", "VI, W = 1")):
        c = rules(m)[k] if k in rules(m) else pol[W_MAIN][0]
        s = simulate(seg, c)
        th, th_h = ci(s["th"])
        px, px_h = ci(s["proxy"])
        tot, tot_h = ci(s["exp"].sum(axis=1))
        e = ev[k]
        mc[k] = dict(th=th, th_h=th_h, px=px, px_h=px_h, s=s, c=c)
        print(f"  {txt}: {day * th:.3f} +- {day * th_h:.3f} lots/day (exact {day * e['th']:.3f}), "
              f"late lots {day * px:.3f} +- {day * px_h:.3f} (exact {day * e['pen']:.3f})")
        print(f"    re-descum lots per day {day * tot:.3f} +- {day * tot_h:.3f}: in the zone at a late PM start "
              f"{day * s['exp'][:, 2].mean():.3f}, at another PM start {day * s['exp'][:, 1].mean():.3f}, "
              f"entered during a PM {day * s['exp'][:, 3].mean():.3f}, met a plating stop {day * s['exp'][:, 0].mean():.3f}; "
              f"late-start lots plated in time: {int(s['kept'])}")

    print("\n== F. Method check: the paper's toy problem, W = 0, Table 1 grid ==")
    keys = list(itertools.product(GRID_K["P"], GRID_K["F"], GRID_K["b"], GRID_D))
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as ex:
        res = list(ex.map(instance, keys, chunksize=4))
        res_b = list(ex.map(partial(instance, run_first=True), keys, chunksize=4))
    f6 = {r["key"]: r for r in res}[FIG6]
    print(f"Figure 6 instance: states {f6['S']}, VI iterations {f6['iters']}, bounds [{f6['lo']:.6f}, {f6['hi']:.6f}], "
          f"at the limit {f6['fixed']['th']:.6f}, VI {f6['vi']['th']:.6f}, improvement {pct(f6['vi']['th'], f6['fixed']['th']):.3f} %")
    print("reading A:")
    table2(res)
    pi_check(res)
    imp_b = np.array([pct(r["vi"]["th"], r["fixed"]["th"]) for r in res_b])
    print(f"reading B: throughput improvement mean {imp_b.mean():.3f} [{imp_b.min():.3f}, {imp_b.max():.3f}]")
    pi_check(res_b)

    # ---- 검증 (needs the results above)
    # ---- 검증: one PASS/FAIL line per check; the tolerance or rule is printed, not the residual
    verdicts, failed = [], []
    def check(name, ok):
        verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
        if not ok: failed.append(name)

    WS = (W_MAIN,) + W_ALT
    check("kit: check_kit.validate finds no problem (exact)", len(check_kit.validate(kit)) == 0)
    hand_p = [1 - math.exp(-1 / 40), 1 - math.exp(-1 / 2), 1 - math.exp(-1 / 50), 1 - math.exp(-1 / 3)]
    got_p = [T1[UP, DOWN], T1[DOWN, UP], T2[UP, DOWN], T2[DOWN, UP]]
    check("end probabilities = 1 - exp(-1/mean) by hand for descum 40 h and 2 h, plating 50 h and 3 h (tol 1e-12)",
          max(abs(a - b) for a, b in zip(got_p, hand_p)) <= 1e-12)
    check("state count = (60 + 12 + 1) x 7 x 4 + (4 - 1) x 13 x 7 x 2 = 2590 (exact)", len(m["r"]) == (P + F + 1) * (B + 1) * 4 + (D - 1) * (F + 1) * (B + 1) * 2 == 2590)

    def stochastic(mm):
        sc = np.asarray(mm["PC"].sum(axis=1)).ravel(); sm = np.asarray(mm["PM"].sum(axis=1)).ravel()
        return bool(np.all(np.abs(sc[mm["canC"]] - 1) <= 1e-12) and np.all(np.abs(sm[mm["canP"]] - 1) <= 1e-12)
                    and mm["PC"].min() >= 0 and mm["PM"].min() >= 0)
    check("transition rows sum to 1 and have no negative entry, models A, clock and B (tol 1e-12)", all(stochastic(x) for x in (m, mt, mb)))
    check(f"value iteration stopped inside its tolerance: hi - lo <= {EPS:g} x lo, W = 1, 0, 5 (rule)",
          all(pol[w][2] - pol[w][1] <= EPS * pol[w][1] for w in WS))
    again = value_iteration(m, W_MAIN)
    check("value iteration repeated gives the same policy and bounds (exact)", bool((again[0] == pol[W_MAIN][0]).all() and again[1:3] == pol[W_MAIN][1:3]))
    check("policy iteration optimum inside the value iteration bounds, W = 1, 0, 5 (tol 1e-12)",
          all(pol[w][1] - 1e-12 <= dchk[w]["g_pi"] <= pol[w][2] + 1e-12 for w in WS))
    check("policy iteration and value iteration choose the same action in every visited state, W = 1, 0, 5 (exact)",
          all(int((dchk[w]["p_pi"] != pol[w][0])[dchk[w]["seen"]].sum()) == 0 for w in WS))
    check("reward of the value iteration policy = policy iteration optimum, W = 1, 0, 5 (tol 1e-9)",
          all(abs(dchk[w]["e"]["th"] - w * dchk[w]["e"]["pen"] - dchk[w]["g_pi"]) <= 1e-9 * dchk[w]["g_pi"] for w in WS))
    check("HiGHS LP optimum = policy iteration optimum, W = 1, 0, 5 (tol 1e-9)",
          all(abs(dchk[w]["g_lp"] - dchk[w]["g_pi"]) <= 1e-9 * dchk[w]["g_pi"] for w in WS))
    check("HiGHS LP uses the same action as value iteration in every window state it uses, W = 1, 0, 5 (exact)",
          all(dchk[w]["same"] == (dchk[w]["used_c"] | dchk[w]["used_p"]).sum() for w in WS))

    def stationary_ok(w):
        c = pol[w][0]; Pm, _ = chain(m, c); pi = dchk[w]["e"]["pi"]
        return bool(abs(pi.sum() - 1) <= 1e-9 and pi.min() >= -1e-12 and np.abs(Pm.T @ pi - pi).max() <= 1e-9)
    check("stationary distribution of each optimal policy: sums to 1, no negative entry, pi P = pi, W = 1, 0, 5 (tol 1e-9)",
          all(stationary_ok(w) for w in WS))
    val = lambda e, w: e["th"] - w * e["pen"]
    others = ("fixed", "empty", "qtime", "vi0", "vi1", "vi5")
    check("each optimal policy earns at least the reward of every simple rule and of the other optima, in its own W (tol 1e-9)",
          all(val(ev[k], w) <= val(ev[f"vi{w:g}"], w) + 1e-9 for w in WS for k in others if k != f"vi{w:g}"))

    check("Monte Carlo (own step code) inside its 95 % interval around the exact value: plated lots and late lots, three rules",
          all(abs(mc[k]["th"] - ev[k]["th"]) <= mc[k]["th_h"] and abs(mc[k]["px"] - ev[k]["pen"]) <= mc[k]["px_h"] for k in mc))
    check("Monte Carlo: no lot that was in the zone at a late PM start was plated in time, three rules (exact)",
          all(int(mc[k]["s"]["kept"]) == 0 for k in mc))
    small = lambda: simulate(seg, mc["fixed"]["c"], reps=20, length=500, burn=50)
    a1_, a2_ = small(), small()
    check("Monte Carlo reproducible: same seed gives the same run (exact)", bool(np.array_equal(a1_["th"], a2_["th"]) and np.array_equal(a1_["exp"], a2_["exp"])))

    hand_S = lambda r: (steps(r["key"])[0] + steps(r["key"])[1] + 1) * (steps(r["key"])[2] + 1) * 4 \
        + (steps(r["key"])[3] - 1) * (steps(r["key"])[1] + 1) * (steps(r["key"])[2] + 1) * 2
    check("paper grid: 864 instances per reading; Figure 6 instance has 9592 states by hand count (exact)",
          len(res) == len(res_b) == 864 and f6["S"] == hand_S(f6) == 9592)
    check(f"paper grid: value iteration stopped inside its tolerance in every instance, both readings (rule hi - lo <= {EPS:g} x lo)",
          all(r["hi"] - r["lo"] <= EPS * r["lo"] for r in res + res_b))
    check("paper grid: policy iteration optimum inside the value iteration bounds in every instance, both readings (tol 1e-12)",
          all(r["lo"] - 1e-12 <= r["g_pi"] <= r["hi"] + 1e-12 for r in res + res_b))
    check("paper grid: relative gap between the value iteration policy and the policy iteration optimum, both readings (tol 1e-9)",
          all(abs(r["g_pi"] - r["vi"]["th"]) / r["g_pi"] <= 1e-9 for r in res + res_b))
    check("paper grid, reading A: policy iteration and value iteration choose the same action in every visited state, 864 instances (exact)",
          all(r["differ"] == 0 for r in res))

    print("\n== 검증 ==")
    print("\n".join(verdicts))
    if failed:
        print(f"{len(failed)} check(s) failed")
        sys.exit(1)
