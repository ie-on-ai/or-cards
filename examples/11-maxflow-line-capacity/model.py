"""Card 11 - max-flow / min-cut: throughput capacity of a line segment. Synthetic numbers.

Manager's words: how many wafers per hour can flow from the stocker to the line through shared
tools? Max-flow gives the ceiling; the min-cut names the bottleneck link that sets it. The two
numbers are always equal (max-flow min-cut theorem).
"""
import time
import networkx as nx

# Directed capacitated network; capacity = wafers/hour. 0=stocker, 4=line.
caps = [(0, 1, 10), (0, 2, 5), (1, 2, 3), (1, 3, 8), (2, 3, 7), (3, 4, 12)]
G = nx.DiGraph()
for u, v, c in caps: G.add_edge(u, v, capacity=c)

t = time.perf_counter()
flow_val, flow = nx.maximum_flow(G, 0, 4)
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX max-flow stocker->line ({ms:.2f} ms): {flow_val} wafers/hr")
print(f"    flow on each link: { {(u,v): flow[u][v] for u,v,_ in caps if flow[u][v]} }")

# Independent check 1: min-cut value must equal max-flow (the theorem).
cut_val, (S, T) = nx.minimum_cut(G, 0, 4)
print(f"(b) min-cut value = {cut_val}; bottleneck side S={sorted(S)}, cut links = "
      f"{[(u,v,G[u][v]['capacity']) for u in S for v in T if G.has_edge(u,v)]}")

# Independent check 2: hand augmenting paths (Ford-Fulkerson by inspection) sum to the same.
# Path 0-1-3-4 pushes 8; path 0-2-3-4 pushes 4 (3->4 already carries 8, room for 4 more).
hand = 8 + 4
print(f"(c) hand augmenting paths: 0-1-3-4 (8) + 0-2-3-4 (4) = {hand}")
print(f"    agree (ceiling 12 wafers/hr, bottleneck is the 3->4 link): {flow_val == cut_val == hand == 12}")
print("    note: rustworkx 0.18.1 has no s-t max-flow; NetworkX is the tool here, petgraph ford_fulkerson/dinics in Rust.")
