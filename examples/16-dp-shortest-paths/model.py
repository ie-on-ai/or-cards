"""Card 16 - shortest paths as dynamic programming (Bellman-Ford). Synthetic numbers.

Manager's words: pick the least-net-cost path through process/test steps. One transition gives a
recovery credit (a negative cost). Dijkstra cannot handle a negative cost; Bellman-Ford can, because
it builds the answer as dynamic programming: d[k][v] = the cheapest way to reach v using at most k
steps. It also flags a negative cycle (a loop that keeps paying out), where no cheapest path exists.
"""
import time
import networkx as nx
import rustworkx as rx

# S=0,A=1,B=2,C=3,D=4; weight = net cost. B->A = -3 is a recovery credit.
edges = [(0, 1, 1), (0, 2, 2), (2, 1, -3), (1, 3, 4), (2, 3, 3), (3, 4, 2), (1, 4, 6)]
G = nx.DiGraph(); G.add_weighted_edges_from(edges)
n = 5; INF = float("inf")

# Hand Bellman-Ford as DP: d[k][v] = cheapest S->v path using at most k edges.
t = time.perf_counter()
d = [[INF]*n for _ in range(n)]; d[0][0] = 0
for k in range(1, n):
    for v in range(n): d[k][v] = d[k-1][v]
    for u, v, w in edges:
        if d[k-1][u] + w < d[k][v]: d[k][v] = d[k-1][u] + w
ms = (time.perf_counter() - t) * 1e3
print(f"(a) hand DP d[k][D] for k=0..4: {[d[k][4] for k in range(n)]}  ({ms:.2f} ms)")
print(f"    cheapest S->D = {d[n-1][4]}")

# Independent checks: NetworkX Bellman-Ford, rustworkx, brute force over all simple paths.
print(f"(b) NetworkX bellman_ford S->D = {nx.bellman_ford_path_length(G, 0, 4)}, path {nx.bellman_ford_path(G, 0, 4)}")
H = rx.PyDiGraph(); H.add_nodes_from(list(range(n))); H.add_edges_from(edges)
print(f"    rustworkx bellman_ford S->D = {rx.digraph_bellman_ford_shortest_path_lengths(H, 0, lambda e: e)[4]}")
brute = min((sum(G[p[i]][p[i+1]]['weight'] for i in range(len(p)-1)), p) for p in nx.all_simple_paths(G, 0, 4))
print(f"(c) brute force cheapest simple path = {brute[0]}, {brute[1]}")

# Dijkstra is not applicable with a negative cost.
try:
    nx.dijkstra_path_length(G, 0, 4); print("(d) Dijkstra: returned (unexpected)")
except ValueError:
    print("(d) Dijkstra raises on the negative credit (needs non-negative weights)")

# A negative cycle (A->B->A = 1 + -3 = -2) means no cheapest path exists.
G.add_edge(1, 2, weight=1)
try:
    nx.bellman_ford_path_length(G, 0, 4); print("(e) negative cycle: not detected (unexpected)")
except nx.NetworkXUnbounded:
    print("(e) adding A->B=1 makes a negative cycle; Bellman-Ford flags it (no finite optimum)")
print(f"    agree (cheapest 5, Dijkstra unusable, negative cycle flagged): {d[n-1][4] == 5 == brute[0]}")
