"""Card 1, drawn on a plane: the same three machine groups with products A and B only (C dropped), so every plan is a
point on a flat board. Invented numbers from card 1 (provenance/2026-11-28-cards-1-2-10.md); no company data.

Manager's words: with two products, the plans that fit the hours form a shape on a board. The best plan sits at a
corner of that shape, which is why a solver's answer looks the way it does.

    max   40 A + 30 B
    s.t.  2 A +   B <= 100    machine group 1
            A + 2 B <=  80    machine group 2
          3 A +   B <=  90    machine group 3
          A, B >= 0

Solved by HiGHS through SciPy, once with its simplex method and once with its interior point method, then checked by
methods that share no code with HiGHS: every corner listed and compared, a hand-written simplex walk with Dantzig's
rule (raise the product with the largest profit per unit first), and a brute-force search over whole units.
"""
import sys
from itertools import combinations, product

import numpy as np
from scipy.optimize import linprog

TOL = 1e-9
LIMIT = 60.0
profit = np.array([40.0, 30.0])
hours = np.array([[2, 1], [1, 2], [3, 1]], float)
cap = np.array([100.0, 80.0, 90.0])
names = ["group 1", "group 2", "group 3"]


def stop(message):
    print("ERROR:", message)
    sys.exit(1)


def highs(cap, method):
    """Best plan by HiGHS; SciPy minimises, so the profit is negated and the marginals flip sign."""
    r = linprog(-profit, A_ub=hours, b_ub=cap, method=method, options={"time_limit": LIMIT})
    if r.status != 0:
        stop(f"linprog {method} did not reach an optimum (status {r.status}: {r.message})")
    return r.x, -r.fun, -r.ineqlin.marginals


def corners(cap):
    """Every point where two boundary lines meet (three groups and the two axes) and every limit holds."""
    rows = np.vstack([hours, -np.eye(2)])           # A >= 0 and B >= 0 written as -A <= 0, -B <= 0
    rhs = np.concatenate([cap, [0.0, 0.0]])
    found = []
    for i, k in combinations(range(len(rows)), 2):
        m = rows[[i, k]]
        if abs(np.linalg.det(m)) < 1e-12:
            continue
        p = np.linalg.solve(m, rhs[[i, k]])
        if np.all(rows @ p <= rhs + 1e-9) and not any(np.allclose(p, q) for q in found):
            found.append(p)
    centre = np.mean(found, axis=0)                 # order around the shape, for printing and drawing
    found.sort(key=lambda p: np.arctan2(p[1] - centre[1], p[0] - centre[0]))
    return [np.where(np.abs(p) < 1e-12, 0.0, p) for p in found]


def dantzig_walk(cap):
    """Textbook simplex on the tableau, starting from making nothing. Dantzig's rule: enter the variable with the
    largest profit per unit still on offer; leave by the ratio test. Returns the corners visited."""
    m, n = hours.shape
    T = np.hstack([hours, np.eye(m), cap[:, None]])
    z = np.concatenate([-profit, np.zeros(m), [0.0]])
    basis = list(range(n, n + m))
    point = lambda: np.array([next((T[i, -1] for i in range(m) if basis[i] == j), 0.0) for j in range(n)])
    path = [point()]
    while True:
        j = int(np.argmin(z[:-1]))
        if z[j] >= -1e-12:
            return path
        ratios = [T[i, -1] / T[i, j] if T[i, j] > 1e-12 else np.inf for i in range(m)]
        i = int(np.argmin(ratios))
        if ratios[i] == np.inf:
            stop("unbounded")
        T[i] /= T[i, j]
        for k in range(m):
            if k != i:
                T[k] -= T[k, j] * T[i]
        z -= z[j] * T[i]
        basis[i] = j
        path.append(point())


def whole_units(cap):
    """Best plan when only whole units can be made, by trying every pair (A, B) that fits."""
    best = None
    for a, b in product(range(0, 101), repeat=2):
        if np.all(hours @ np.array([a, b]) <= cap):
            v = profit @ np.array([a, b])
            if best is None or v > best[0]:
                best = (v, a, b)
    return best


if __name__ == "__main__":
    x_ds, obj_ds, duals = highs(cap, "highs-ds")
    x_ipm, obj_ipm, _ = highs(cap, "highs-ipm")
    print("two products on a plane (card 1 without C)")
    print(f"HiGHS dual simplex: plan A,B = {np.round(x_ds, 6)}  profit = {obj_ds:.4f}")
    print(f"HiGHS interior point: plan A,B = {np.round(x_ipm, 6)}  profit = {obj_ipm:.4f}")
    used = hours @ x_ds
    for i in range(3):
        print(f"  {names[i]}: used {used[i]:.4f} of {cap[i]:.0f} h, shadow price {duals[i]:.4f}")

    cs = corners(cap)
    print("corners of the shape (A, B) and their profit:")
    for p in cs:
        print(f"  ({p[0]:.4f}, {p[1]:.4f})  profit {profit @ p:.4f}")
    best = max(cs, key=lambda p: profit @ p)

    walk = dantzig_walk(cap)
    print("simplex walk with Dantzig's rule:", " -> ".join(f"({p[0]:.4f}, {p[1]:.4f})" for p in walk),
          f" steps = {len(walk) - 1}")

    print("one extra hour on each group, re-solved (fractional units allowed):")
    gains, plus = [], []
    for i in range(3):
        c2 = cap.copy(); c2[i] += 1
        x2, o2, _ = highs(c2, "highs-ds")
        gains.append(o2 - obj_ds); plus.append(x2)
        print(f"  +1 h on {names[i]}: plan A,B = {np.round(x2, 6)}  profit gain = {gains[i]:.4f}")

    print("whole units only (every whole plan tried) against fractional units (HiGHS), extra hours on group 2:")
    steps, lp = [], []
    for extra in range(0, 6):
        c2 = cap.copy(); c2[1] += extra
        v, a, b = whole_units(c2)
        steps.append(v); lp.append(highs(c2, "highs-ds")[1])
        print(f"  +{extra} h: best whole plan A,B = ({a}, {b})  profit = {v:.0f}   fractional profit = {lp[-1]:.4f}")

    print("\n== 검증 ==")
    failed = []

    def check(name, ok):
        print(f"{'PASS' if ok else 'FAIL'} {name} (tol {TOL:g})")
        if not ok:
            failed.append(name)

    close = lambda a, b: bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) <= TOL * (1 + np.abs(np.asarray(b)))))
    check("interior point plan = simplex plan", close(x_ipm, x_ds))
    check("interior point profit = simplex profit", close(obj_ipm, obj_ds))
    check("best listed corner = HiGHS plan", close(best, x_ds))
    check("best listed corner profit = HiGHS profit", close(profit @ best, obj_ds))
    check("no listed corner beats the HiGHS profit", all(profit @ p <= obj_ds + TOL for p in cs))
    check("hand simplex walk ends at the HiGHS plan", close(walk[-1], x_ds))
    check("every corner on the walk is a listed corner", all(any(close(p, q) for q in cs) for p in walk))
    check("+1 h re-solve gain = shadow price, every group", close(gains, duals))
    check("group with spare hours has shadow price 0", all(abs(duals[i]) <= TOL for i in range(3) if used[i] < cap[i] - TOL))
    check("whole-unit best with no extra hour = LP profit", close(steps[0], obj_ds))
    check("whole units never beat fractional units, every extra hour", all(s <= f + TOL for s, f in zip(steps, lp)))
    check("fractional profit rises by the shadow price per hour, +0 to +5 h", close(np.diff(lp), duals[1]))
    check("+5 h: whole-unit profit = fractional profit", close(steps[5], lp[5]))
    if failed:
        print(f"{len(failed)} check(s) failed")
        sys.exit(1)
