"""Card 10 - minimum spanning tree: connecting tools/sensors with least cable. Synthetic numbers.

Manager's words: link every tool and sensor so the whole set stays connected, using the least
total cable length. A minimum spanning tree picks the cheapest set of links with no loops.
"""
import time
from itertools import combinations
import networkx as nx
import rustworkx as rx

# Undirected layout graph; weight = cable length in metres.
edges = [(0, 1, 4), (0, 2, 3), (1, 2, 1), (1, 3, 2), (2, 3, 4),
         (3, 4, 2), (4, 5, 3), (3, 5, 6), (2, 4, 5)]
G = nx.Graph(); G.add_weighted_edges_from(edges)
n = G.number_of_nodes()

t = time.perf_counter()
mst = nx.minimum_spanning_tree(G, algorithm="kruskal")
w = sum(d["weight"] for _, _, d in mst.edges(data=True))
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX Kruskal MST ({ms:.2f} ms): {sorted(mst.edges())}, total {w} m")

# Independent check 1: rustworkx MST total weight.
H = rx.PyGraph(); H.add_nodes_from(list(range(n))); H.add_edges_from(edges)
rmst = rx.minimum_spanning_tree(H, weight_fn=lambda e: e)
rw = sum(e[2] for e in rmst.weighted_edge_list())
print(f"(b) rustworkx MST total = {rw} m, edges = {rmst.weighted_edge_list()}")

# Independent check 2: Prim's algorithm (a second method) must give the same weight.
pw = sum(d["weight"] for _, _, d in nx.minimum_spanning_tree(G, algorithm="prim").edges(data=True))
print(f"(c) NetworkX Prim MST total = {pw} m")

# Independent check 3: brute force over every 5-edge subset that is a spanning tree (126 subsets).
best = None
for subset in combinations(edges, n - 1):
    T = nx.Graph(); T.add_nodes_from(range(n)); T.add_weighted_edges_from(subset)
    if nx.is_connected(T):
        tw = sum(e[2] for e in subset)
        if best is None or tw < best: best = tw
print(f"(d) brute force cheapest spanning tree = {best} m")
print(f"    agree (least cable 11 m, {n-1} links, connected): {w == rw == pw == best == 11 and nx.is_connected(mst)}")
