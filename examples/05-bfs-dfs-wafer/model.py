"""Card 5 - graph representation + BFS/DFS: a wafer bin-map as a grid graph. Synthetic numbers.

Manager's words: a wafer map is a grid of dies. Moving to a neighbouring die is one hop.
BFS finds the fewest hops between two dies; DFS walks a whole region. The same map can be
stored as an adjacency list or an adjacency matrix; both must agree on who neighbours whom.
"""
import time
import numpy as np
import networkx as nx

R = C = 4                                   # a 4x4 die map, 16 dies, index = row*C + col
G = nx.grid_2d_graph(R, C)                  # orthogonal neighbours only
G = nx.convert_node_labels_to_integers(G)   # relabel (r,c) -> r*C+c for readability

# BFS from die 0: fewest hops to every die.
t = time.perf_counter()
dist = nx.single_source_shortest_path_length(G, 0)
ms = (time.perf_counter() - t) * 1e3
print(f"(a) BFS hop distances from die 0 ({ms:.2f} ms): die 15 = {dist[15]} hops")

# Independent check: fewest edges over ALL simple paths 0->15 (brute force, tiny map).
brute = min(len(p) - 1 for p in nx.all_simple_paths(G, 0, 15))
print(f"    brute force over all simple paths 0->15: {brute} hops")

# DFS walk from die 0: visits every reachable die once.
dfs = list(nx.dfs_preorder_nodes(G, 0))
print(f"(b) DFS preorder from die 0: {len(dfs)} dies visited, all 16 reached = {len(dfs) == R*C}")

# Representation check: adjacency list vs adjacency matrix give the same neighbour sets.
A = nx.to_numpy_array(G, dtype=int)
same = all(set(np.flatnonzero(A[u])) == set(G.neighbors(u)) for u in G.nodes)
print(f"(c) adjacency list == adjacency matrix for every die: {same}")
print(f"    die 0 neighbours (list) = {sorted(G.neighbors(0))}; die 15 hops = {dist[15]} (3 right + 3 down)")
