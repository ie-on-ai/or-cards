"""Card 7 - topological sort (DAG): ordering process-flow / recipe steps. Synthetic numbers.

Manager's words: recipe steps depend on earlier steps. A topological sort gives a sequence where
every step comes after all its prerequisites. If the dependencies form a loop, no valid sequence
exists and the flow is impossible.
"""
import time
from collections import deque
import networkx as nx
import rustworkx as rx

steps = ["wafer-start", "oxidation", "litho", "etch", "implant", "anneal", "metrology"]
deps = [(0, 1), (1, 2), (2, 3), (2, 4), (3, 5), (4, 5), (5, 6)]   # u must run before v
G = nx.DiGraph(); G.add_nodes_from(range(7)); G.add_edges_from(deps)

t = time.perf_counter()
order = list(nx.topological_sort(G))
ms = (time.perf_counter() - t) * 1e3
pos = {n: i for i, n in enumerate(order)}
ok = all(pos[u] < pos[v] for u, v in deps)
print(f"(a) NetworkX toposort ({ms:.2f} ms): {[steps[i] for i in order]}")
print(f"    every prerequisite before its step: {ok}")

# Independent check 1: rustworkx topological sort, also a valid order.
D = rx.PyDiGraph(); D.add_nodes_from(list(range(7))); D.add_edges_from([(u, v, None) for u, v in deps])
rorder = list(rx.topological_sort(D)); rpos = {n: i for i, n in enumerate(rorder)}
print(f"(b) rustworkx order valid: {all(rpos[u] < rpos[v] for u, v in deps)}  ({rorder})")

# Independent check 2: hand Kahn's algorithm (peel zero-indegree nodes).
indeg = {n: G.in_degree(n) for n in G}; q = deque(n for n in G if indeg[n] == 0); kahn = []
while q:
    u = q.popleft(); kahn.append(u)
    for v in G.successors(u):
        indeg[v] -= 1
        if indeg[v] == 0: q.append(v)
kpos = {n: i for i, n in enumerate(kahn)}
print(f"(c) hand Kahn order valid: {all(kpos[u] < kpos[v] for u, v in deps)}  ({kahn})")

# A circular dependency makes the flow impossible.
G.add_edge(6, 2)
print(f"(d) after adding metrology->litho: is DAG = {nx.is_directed_acyclic_graph(G)}, cycle = {nx.find_cycle(G)}")
