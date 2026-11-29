"""Card 9 - strongly connected components: re-entrant flow loops. Synthetic numbers.

Manager's words: in a re-entrant flow a lot visits the same tools again. A strongly connected
component is a group of tools that all feed back into one another - a loop. Splitting the flow
into SCCs separates the loops from the one-way steps.
"""
import time
import networkx as nx
import rustworkx as rx

# Directed tool flow with two re-entrant loops: 1<->2 and 3<->4<->5.
edges = [(0, 1), (1, 2), (2, 1), (2, 3), (3, 4), (4, 5), (5, 3), (5, 6)]
G = nx.DiGraph(); G.add_nodes_from(range(7)); G.add_edges_from(edges)

t = time.perf_counter()
scc = sorted((sorted(c) for c in nx.strongly_connected_components(G)), key=lambda c: c[0])
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX SCCs ({ms:.2f} ms): {scc}")

# Independent check 1: rustworkx SCCs.
D = rx.PyDiGraph(); D.add_nodes_from(list(range(7))); D.add_edges_from([(u, v, None) for u, v in edges])
rscc = sorted((sorted(c) for c in rx.strongly_connected_components(D)), key=lambda c: c[0])
print(f"(b) rustworkx SCCs: {rscc}")

# Independent check 2: hand Kosaraju (finish order on G, then DFS on the transpose).
seen = set(); finish = []
def dfs1(u):
    stack = [(u, iter(G.successors(u)))]
    seen.add(u)
    while stack:
        node, it = stack[-1]
        adv = False
        for v in it:
            if v not in seen:
                seen.add(v); stack.append((v, iter(G.successors(v)))); adv = True; break
        if not adv:
            finish.append(node); stack.pop()
for n in G:
    if n not in seen: dfs1(n)
T = G.reverse(); seen2 = set(); kscc = []
for root in reversed(finish):
    if root in seen2: continue
    comp = []; stack = [root]; seen2.add(root)
    while stack:
        u = stack.pop(); comp.append(u)
        for v in T.successors(u):
            if v not in seen2: seen2.add(v); stack.append(v)
    kscc.append(sorted(comp))
kscc = sorted(kscc, key=lambda c: c[0])
print(f"(c) hand Kosaraju SCCs: {kscc}")
print(f"    agree (4 SCCs: {{0}}, {{1,2}}, {{3,4,5}}, {{6}}): {scc == rscc == kscc == [[0],[1,2],[3,4,5],[6]]}")
