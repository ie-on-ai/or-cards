"""Card 13 - graph coloring: scheduling conflicting test operations. Synthetic numbers.

Manager's words: some test operations conflict (they need the same handler or fixture) and cannot
share a time slot. Coloring assigns each operation a slot so conflicting ones differ. Fewer colors
means fewer slots. Greedy coloring is fast but not always the smallest possible.
"""
import time
from itertools import product
import networkx as nx
import rustworkx as rx

# Conflict graph: a triangle (0,1,2) forces 3 slots; 2-3 and 3-4 and 0-4 add conflicts.
edges = [(0, 1), (1, 2), (2, 0), (2, 3), (3, 4), (4, 0)]
G = nx.Graph(); G.add_nodes_from(range(5)); G.add_edges_from(edges)

t = time.perf_counter()
col = nx.greedy_color(G, strategy="DSATUR")
ms = (time.perf_counter() - t) * 1e3
used = len(set(col.values()))
proper = all(col[u] != col[v] for u, v in G.edges())
print(f"(a) NetworkX DSATUR coloring ({ms:.2f} ms): {col}, {used} slots, proper = {proper}")

# Independent check 1: rustworkx saturation-degree greedy coloring.
H = rx.PyGraph(); H.add_nodes_from(list(range(5))); H.add_edges_from([(u, v, None) for u, v in edges])
rcol = rx.graph_greedy_color(H, strategy=rx.ColoringStrategy.Saturation)
rproper = all(rcol[u] != rcol[v] for u, v in edges)
print(f"(b) rustworkx coloring: {dict(rcol)}, {len(set(rcol.values()))} slots, proper = {rproper}")

# Independent check 2: brute-force chromatic number (try k=1,2,3,... colorings of 5 nodes).
chi = None
for k in range(1, 6):
    if any(all(c[u] != c[v] for u, v in edges) for c in product(range(k), repeat=5)):
        chi = k; break
print(f"(c) brute-force chromatic number = {chi}")
print(f"    agree (3 slots, proper, greedy optimal here): {used == len(set(rcol.values())) == chi == 3 and proper and rproper}")
print("    note: greedy coloring is not optimal in general; on this graph it meets the chromatic number.")
