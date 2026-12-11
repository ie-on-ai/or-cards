"""Card 12 - bipartite matching: assigning jobs to capable machines. Synthetic numbers.

Manager's words: each job can run on only some machines, and a machine takes one job. A maximum
matching fits the most jobs. A naive first-come assignment can leave a job unplaced even when a
better assignment exists - that is why the algorithm matters.
"""
import time
from itertools import combinations
import networkx as nx
import rustworkx as rx

# Jobs 0..3, machines 4..7. Edge = job can run on that machine.
edges = [(0, 4), (0, 5), (1, 4), (2, 5), (2, 6), (3, 6), (3, 7)]
jobs = [0, 1, 2, 3]
G = nx.Graph(); G.add_edges_from(edges)

t = time.perf_counter()
m = nx.bipartite.maximum_matching(G, top_nodes=jobs)
pairs = sorted((u, v) for u, v in m.items() if u in jobs)
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX maximum matching ({ms:.2f} ms): {len(pairs)} jobs placed, {pairs}")

# Independent check 1: rustworkx max-cardinality matching.
H = rx.PyGraph(); H.add_nodes_from(list(range(8))); H.add_edges_from([(u, v, None) for u, v in edges])
rm = rx.max_weight_matching(H, max_cardinality=True)
print(f"(b) rustworkx matching size = {len(rm)}, edges = {sorted(tuple(sorted(e)) for e in rm)}")  # set: order and pair orientation vary per run

# Independent check 2: brute force - largest set of edges with no shared endpoint (small graph).
best = 0
for k in range(len(edges), 0, -1):
    if any(len({u for u, _ in sub}) == k and len({v for _, v in sub}) == k
           for sub in combinations(edges, k)):
        best = k; break
print(f"(c) brute force maximum matching size = {best}")

# A naive greedy (first available machine) places only 3: job0 takes machine4, blocking job1.
allow = {j: [v for u, v in edges if u == j] for j in jobs}
greedy = {}; used = set()
for j in jobs:
    for v in allow[j]:
        if v not in used: greedy[j] = v; used.add(v); break
print(f"(d) naive first-come greedy places {len(greedy)} jobs: {greedy}")
print(f"    agree (max 4, greedy only 3): {len(pairs) == len(rm) == best == 4 and len(greedy) == 3}")
