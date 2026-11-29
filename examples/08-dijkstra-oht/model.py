"""Card 8 - Dijkstra (weighted shortest path): an OHT route between tools. Synthetic numbers.

Manager's words: a carrier moves between tools; each segment takes a number of seconds. Dijkstra
finds the fastest route from the stocker to the destination tool. It needs non-negative travel
times; a negative segment would break it.
"""
import time
import networkx as nx
import rustworkx as rx

# Undirected bay graph; weight = travel seconds between tools.
edges = [("S", "A", 7), ("S", "B", 9), ("S", "E", 14), ("A", "B", 10), ("A", "C", 15),
         ("B", "C", 11), ("B", "E", 2), ("C", "D", 6), ("E", "D", 9)]
G = nx.Graph(); G.add_weighted_edges_from(edges)

t = time.perf_counter()
path = nx.dijkstra_path(G, "S", "D"); length = nx.dijkstra_path_length(G, "S", "D")
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX Dijkstra S->D ({ms:.2f} ms): {path}, {length} s")

# Independent check 1: rustworkx Dijkstra distances on the same graph.
ids = {n: i for i, n in enumerate(G.nodes)}
H = rx.PyGraph(); H.add_nodes_from(list(G.nodes))
H.add_edges_from([(ids[u], ids[v], w) for u, v, w in edges])
rd = rx.graph_dijkstra_shortest_path_lengths(H, ids["S"], lambda e: e)
print(f"(b) rustworkx distance S->D = {rd[ids['D']]} s")

# Independent check 2: cheapest over ALL simple paths (brute force, tiny graph).
brute = min((sum(G[p[i]][p[i+1]]["weight"] for i in range(len(p)-1)), p)
            for p in nx.all_simple_paths(G, "S", "D"))
print(f"(c) brute force cheapest simple path: {brute[1]}, {brute[0]} s")
print(f"    agree (fastest route 20 s): {length == rd[ids['D']] == brute[0] == 20}")
