"""Card 14 - network flow: assignment, transport (min-cost flow), shortest path. Synthetic numbers.

Manager's words: (a) give each of 6 jobs its own machine at the least total minutes;
(b) ship lots from 2 stockers to 3 lines at least cost, with lane limits;
(c) find the cheapest route through a small floor graph.

All three are the same LP, a flow on a graph with one balance row per node:
    min  sum_arcs cost_a f_a    s.t.  out_u - in_u = supply_u  (balance_u),   0 <= f_a <= cap_a
The models are written in discopt (the modelling layer) and solved by discopt's own call. They are checked by
independent methods: OR-Tools' network solvers (integer costs), NetworkX, brute force, and the exported .mps in HiGHS.
OR-Tools wants integer costs, so costs are whole numbers.
"""
import sys
import tempfile
import time
import warnings
from itertools import permutations
from pathlib import Path

import numpy as np
import networkx as nx
import discopt
import discopt.modeling as dm
import highspy
from ortools.graph.python import linear_sum_assignment, min_cost_flow

# discopt warns about variables with open bounds; here every variable has finite bounds, but a default box is still
# reported for some, so that one message is silenced; it does not change the model.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9        # tolerance of every check below
LIMIT = 60.0      # seconds allowed per discopt or HiGHS call; the card-size run takes well under a second
# The OR-Tools network solvers (assignment, min-cost flow) have no time option; they are polynomial and the card is tiny.


def stop(message):
    """A solver that did not finish with an optimum never yields a printed result."""
    print("ERROR:", message)
    sys.exit(1)


def solved(model, what):
    r = model.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt on {what} did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return r


def highs_on_export(model, what):
    """The exported .mps, solved by HiGHS directly (HiGHS has no memory limit option; the time limit is set)."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.mps"
        model.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)
        h.readModel(str(path))
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            stop(f"HiGHS on the exported file of {what} did not reach an optimum (limit {LIMIT:g} s)")
        return h.getInfo().objective_function_value, np.array(h.getSolution().col_value)


def scalar(r, v):
    return float(np.asarray(r.value(v)).ravel()[0])


# (a) Assignment. t[j][k] = minutes for job j on machine k. Each job gets one machine and vice versa.
t = np.random.default_rng(7).integers(10, 60, size=(6, 6))
N = range(6)
print("cost matrix (minutes; rows = jobs 0 to 5, columns = machines 0 to 5):")
for row in t:
    print("   ", " ".join(f"{int(v):2d}" for v in row))
ma = dm.Model("assign")
xa = ma.continuous("x", shape=(6, 6), lb=0, ub=1)                                       # 0 <= x_jk <= 1
ma.minimize(dm.sum(lambda j: dm.sum(lambda k: t[j, k] * xa[j, k], over=N), over=N))     # min sum t_jk x_jk
for j in N:
    ma.subject_to(dm.sum(lambda k: xa[j, k], over=N) == 1, name=f"job_{j}")             # (job_j)
for k in N:
    ma.subject_to(dm.sum(lambda j: xa[j, k], over=N) == 1, name=f"machine_{k}")         # (machine_k)
start = time.perf_counter(); ra = solved(ma, "assignment"); t_a = time.perf_counter() - start
XA = np.asarray(ra.value(xa)).reshape(6, 6)
mine = [int(v) for v in XA.argmax(axis=1)]
print(f"(a) discopt {discopt.__version__} assignment {ra.status.upper()} ({t_a*1e3:.2f} ms): job->machine {mine}  total = {round(ra.objective)}")
print("    chosen minutes per job:", [int(t[j, mine[j]]) for j in N])
start = time.perf_counter()
best = min(permutations(N), key=lambda p: sum(t[j, p[j]] for j in N))
ms = (time.perf_counter() - start) * 1e3
print(f"    brute force over 720 permutations ({ms:.2f} ms): {list(best)}  total = {sum(t[j, best[j]] for j in N)}")

# (b) Transport as min-cost flow. Nodes 0,1 = stockers (supply 40, 30); 2,3,4 = lines (demand 20, 30, 20).
arcs = [(0, 2, 25, 4), (0, 3, 25, 6), (0, 4, 25, 9), (1, 2, 20, 5), (1, 3, 30, 3), (1, 4, 20, 7)]  # from,to,cap,unit cost
supply = [40, 30, -20, -30, -20]
A = range(len(arcs))
mb = dm.Model("transport")
fb = [mb.continuous(f"f_{u}_{v}", lb=0, ub=cap) for u, v, cap, _ in arcs]                # 0 <= f_a <= cap_a
mb.minimize(dm.sum(lambda a: arcs[a][3] * fb[a], over=A))                                # min sum cost_a f_a
for n in range(5):
    out = [a for a in A if arcs[a][0] == n]
    inn = [a for a in A if arcs[a][1] == n]
    mb.subject_to(sum((fb[a] for a in out), 0) - sum((fb[a] for a in inn), 0) == supply[n], name=f"balance_{n}")
rb = solved(mb, "transport")
flow_b = [scalar(rb, fb[a]) for a in A]
print(f"(b) discopt min-cost flow {rb.status.upper()}: cost = {round(rb.objective)}")
print("    flows:", {(arcs[a][0], arcs[a][1]): round(flow_b[a]) for a in A if flow_b[a] > 0.5})

# (c) Shortest path on a small floor graph (undirected, cost = metres between stations): one unit of flow, both directions.
edges = [("S", "A", 7), ("S", "B", 9), ("S", "F", 14), ("A", "B", 10), ("A", "C", 15), ("B", "C", 11),
         ("B", "F", 2), ("C", "D", 6), ("F", "D", 9)]
H = nx.Graph(); H.add_weighted_edges_from(edges)
darcs = [(u, v, w) for u, v, w in edges] + [(v, u, w) for u, v, w in edges]
D = range(len(darcs))
mc = dm.Model("path")
yc = [mc.continuous(f"y_{u}_{v}", lb=0, ub=1) for u, v, _ in darcs]                      # 0 <= y_a <= 1
mc.minimize(dm.sum(lambda a: darcs[a][2] * yc[a], over=D))                               # min sum w_a y_a
for n in H.nodes:
    rhs = 1 if n == "S" else (-1 if n == "D" else 0)
    out = [a for a in D if darcs[a][0] == n]
    inn = [a for a in D if darcs[a][1] == n]
    mc.subject_to(sum((yc[a] for a in out), 0) - sum((yc[a] for a in inn), 0) == rhs, name=f"balance_{n}")
rc = solved(mc, "shortest path")
y_val = [scalar(rc, yc[a]) for a in D]
used = {(darcs[a][0], darcs[a][1]) for a in D if y_val[a] > 0.5}
path = ["S"]
while path[-1] != "D":
    path.append(next(v for (u, v) in used if u == path[-1]))
print(f"(c) discopt shortest path S->D as 1 unit of flow: {path} {round(rc.objective)}")

# ---- independent checks --------------------------------------------------------------------------------------
# (a) OR-Tools assignment
a = linear_sum_assignment.SimpleLinearSumAssignment()
for j in N:
    for k in N:
        a.add_arc_with_cost(j, k, int(t[j, k]))
status = a.solve()
if status.name != "OPTIMAL":
    stop(f"OR-Tools assignment ended {status.name}")
ort_map = [a.right_mate(j) for j in N]
print(f"(a) OR-Tools assignment {status.name}: job->machine {ort_map}  total = {a.optimal_cost()}")
# (b) OR-Tools min-cost flow, NetworkX network simplex
f = min_cost_flow.SimpleMinCostFlow()
for u, v, cap, c in arcs:
    f.add_arc_with_capacity_and_unit_cost(u, v, cap, c)
for n, s in enumerate(supply):
    f.set_node_supply(n, s)
status = f.solve()
if status.name != "OPTIMAL":
    stop(f"OR-Tools min-cost flow ended {status.name}")
ort_flow = [f.flow(a_) for a_ in range(f.num_arcs())]
print(f"(b) OR-Tools min-cost flow {status.name}: cost = {f.optimal_cost()}")
print("    flows:", {(f.tail(i), f.head(i)): f.flow(i) for i in range(f.num_arcs()) if f.flow(i)})
G = nx.DiGraph()
for n, s in enumerate(supply):
    G.add_node(n, demand=-s)                     # NetworkX: demand = -supply
for u, v, cap, c in arcs:
    G.add_edge(u, v, capacity=cap, weight=c)
nx_cost = nx.min_cost_flow_cost(G)
print("    NetworkX network simplex cost =", nx_cost)
# (c) NetworkX Dijkstra, all simple paths, OR-Tools with 1 unit
dij = nx.dijkstra_path(H, "S", "D"); dij_len = nx.dijkstra_path_length(H, "S", "D")
print("(c) NetworkX Dijkstra S->D:", dij, dij_len)
brute = min((sum(H[p[i]][p[i + 1]]["weight"] for i in range(len(p) - 1)), p) for p in nx.all_simple_paths(H, "S", "D"))
print("    all simple paths, cheapest:", brute[1], brute[0])
ids = {n: i for i, n in enumerate(H.nodes)}
g = min_cost_flow.SimpleMinCostFlow()
for u, v, w in edges:
    g.add_arc_with_capacity_and_unit_cost(ids[u], ids[v], 1, w)
    g.add_arc_with_capacity_and_unit_cost(ids[v], ids[u], 1, w)
g.set_node_supply(ids["S"], 1); g.set_node_supply(ids["D"], -1)
if g.solve().name != "OPTIMAL":
    stop("OR-Tools shortest path ended non-optimal")
print("    OR-Tools min-cost flow with 1 unit:", g.optimal_cost())

# Exported files in HiGHS: objective and every variable.
ha, hxa = highs_on_export(ma, "assignment")
hb, hxb = highs_on_export(mb, "transport")
hc, hxc = highs_on_export(mc, "shortest path")

# Verification: one line per check, tolerance printed (not the residual), every variable compared.
print("\n== 검증 ==")
failed = []


def check(name, ok, rule=None):
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule or f'tol {TOL:g}'})")
    if not ok:
        failed.append(name)


close = lambda u, w: bool(np.all(np.abs(np.asarray(u, float) - np.asarray(w, float)) <= TOL * (1 + np.abs(np.asarray(w, float)))))
perm = np.zeros((6, 6)); perm[list(N), ort_map] = 1
check("(a) x is 0 or 1 in every cell, one machine per job and one job per machine",
      bool(np.all(np.abs(XA - XA.round()) <= TOL) and np.all(np.abs(XA.sum(0) - 1) <= TOL) and np.all(np.abs(XA.sum(1) - 1) <= TOL)))
check("(a) OR-Tools assignment: total", close(a.optimal_cost(), ra.objective))
check("(a) OR-Tools assignment: x, every cell", close(perm, XA))
bp = np.zeros((6, 6)); bp[list(N), list(best)] = 1
check("(a) brute force over 720 permutations: total", close(sum(t[j, best[j]] for j in N), ra.objective))
check("(a) brute force over 720 permutations: x, every cell", close(bp, XA))
check("(a) exported .mps in HiGHS: total", close(ha, ra.objective))
check("(a) exported .mps in HiGHS: x, every cell", close(hxa, XA.ravel()))
fl = np.array(flow_b)
bal = [sum(fl[a_] for a_ in A if arcs[a_][0] == n) - sum(fl[a_] for a_ in A if arcs[a_][1] == n) for n in range(5)]
check("(b) flows within capacity and balanced at every node",
      bool(np.all(fl >= -TOL) and all(fl[a_] <= arcs[a_][2] + TOL for a_ in A) and close(bal, supply)))
check("(b) OR-Tools min-cost flow: cost", close(f.optimal_cost(), rb.objective))
check("(b) OR-Tools min-cost flow: flow, every arc", close(ort_flow, fl))
check("(b) NetworkX network simplex: cost", close(nx_cost, rb.objective))
check("(b) exported .mps in HiGHS: cost", close(hb, rb.objective))
check("(b) exported .mps in HiGHS: flow, every arc", close(hxb, fl))
yv = np.array(y_val)
check("(c) y is 0 or 1 on every arc", bool(np.all(np.abs(yv - yv.round()) <= TOL)))
check("(c) NetworkX Dijkstra: length", close(dij_len, rc.objective))
check("(c) NetworkX Dijkstra: path", dij == path, "same node sequence")
check("(c) all simple paths: length", close(brute[0], rc.objective))
check("(c) all simple paths: path", brute[1] == path, "same node sequence")
check("(c) OR-Tools min-cost flow with 1 unit: length", close(g.optimal_cost(), rc.objective))
check("(c) exported .mps in HiGHS: length", close(hc, rc.objective))
check("(c) exported .mps in HiGHS: y, every arc", close(hxc, yv))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
