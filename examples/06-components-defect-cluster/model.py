"""Card 6 - connected components / union-find: defect clustering on a wafer map. Synthetic numbers.

Manager's words: failing dies that touch each other form one defect cluster. A long connected
cluster looks like a scratch; isolated single fails look like random particles. Grouping the
failing dies into connected components tells the two apart.
"""
import time
import networkx as nx
import rustworkx as rx

R = C = 6                                   # 6x6 map, index = row*C + col
full = nx.convert_node_labels_to_integers(nx.grid_2d_graph(R, C))
# A connected "scratch" (each step orthogonal-adjacent) plus three isolated fails.
scratch = [0, 1, 7, 8, 14, 15]              # (0,0)(0,1)(1,1)(1,2)(2,2)(2,3)
isolated = [35, 24, 5]                      # (5,5)(4,0)(0,5)
fail = set(scratch) | set(isolated)
F = full.subgraph(fail).copy()              # only failing dies, edges between failing neighbours

t = time.perf_counter()
cc = sorted((sorted(c) for c in nx.connected_components(F)), key=len, reverse=True)
ms = (time.perf_counter() - t) * 1e3
print(f"(a) NetworkX connected components ({ms:.2f} ms): {len(cc)} clusters, sizes {[len(c) for c in cc]}")
print(f"    largest cluster (the scratch) = {cc[0]}")

# Independent check 1: rustworkx on the same failing-die graph (failing dies only).
fnode = sorted(fail); idx = {u: i for i, u in enumerate(fnode)}
H = rx.PyGraph(); H.add_nodes_from(fnode)
H.add_edges_from([(idx[u], idx[v], None) for u, v in F.edges()])
rcc = sorted((len(c) for c in rx.connected_components(H)), reverse=True)
print(f"(b) rustworkx cluster sizes = {rcc}")

# Independent check 2: hand union-find over the failing edges.
parent = {u: u for u in fail}
def find(x):
    while parent[x] != x:
        parent[x] = parent[parent[x]]; x = parent[x]
    return x
for u, v in F.edges():
    parent[find(u)] = find(v)
sizes = sorted((sum(find(u) == r for u in fail) for r in {find(u) for u in fail}), reverse=True)
print(f"(c) hand union-find cluster sizes = {sizes}")
print(f"    agree (4 clusters: one scratch of 6 + 3 singles): {len(cc) == 4 and [len(c) for c in cc] == rcc == sizes == [6,1,1,1]}")
