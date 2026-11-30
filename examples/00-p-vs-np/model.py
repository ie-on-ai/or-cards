"""Card 0 (prologue) - P vs NP: a fast exact algorithm exists, or brute force blows up. Synthetic numbers.

Manager's words: send a carrier to ONE destination and it is a shortest-path problem (in P): Dijkstra
solves it fast even for hundreds of tools. Send a carrier that must visit EVERY tool once and return and
it is the Traveling Salesman Problem (NP-hard): no known fast exact algorithm, and brute force over all
tours explodes factorially. This is the map the whole track uses - which side of the P/NP line a problem
sits on tells you whether to reach for an exact algorithm or a heuristic, and what 'good enough' costs.
"""
import math
import time
from itertools import permutations
import numpy as np
import networkx as nx

# --- P side: Dijkstra is fast and stays fast as n grows (polynomial) ---
print("(P) Dijkstra shortest path, wall time vs graph size:")
for n in (50, 100, 200, 400):
    G = nx.gnp_random_graph(n, 0.3, seed=n)              # undirected, connected w.h.p.
    rng = np.random.default_rng(n)
    for u, v in G.edges(): G[u][v]["weight"] = int(rng.integers(1, 100))
    t = time.perf_counter(); nx.dijkstra_path_length(G, 0, n - 1); ms = (time.perf_counter() - t) * 1e3
    print(f"    n={n:>3}: {ms:6.2f} ms")
# verify Dijkstra on a small fixed graph against brute force over all simple paths
H = nx.gnp_random_graph(8, 0.5, seed=7)
rng = np.random.default_rng(7)                           # one generator for all edges
for u, v in H.edges(): H[u][v]["weight"] = int(rng.integers(1, 50))
dj = nx.dijkstra_path_length(H, 0, 7)
bf = min(sum(H[p[i]][p[i+1]]["weight"] for i in range(len(p)-1)) for p in nx.all_simple_paths(H, 0, 7))
print(f"    check: Dijkstra 0->7 = {dj}, brute force = {bf}, agree = {dj == bf}")

# --- NP-hard side: brute-force TSP blows up factorially ---
def tsp_brute(dist):
    n = len(dist); best = float("inf")
    for p in permutations(range(1, n)):                  # fix start city 0; (n-1)! tours
        route = (0,) + p + (0,)
        c = sum(dist[route[i]][route[i+1]] for i in range(n))
        if c < best: best = c
    return best
def held_karp(dist):                                     # exact DP, O(n^2 2^n): a second exact method
    n = len(dist); INF = float("inf"); dp = [[INF]*n for _ in range(1 << n)]; dp[1][0] = 0
    for mask in range(1 << n):
        for u in range(n):
            if not (mask >> u & 1) or dp[mask][u] == INF: continue
            for v in range(n):
                if mask >> v & 1: continue
                nm = mask | (1 << v)
                if dp[mask][u] + dist[u][v] < dp[nm][v]: dp[nm][v] = dp[mask][u] + dist[u][v]
    full = (1 << n) - 1
    return min(dp[full][u] + dist[u][0] for u in range(1, n))

print("(NP-hard) brute-force TSP, tours and wall time vs n:")
rng = np.random.default_rng(3); prev = None; check = None
for n in (6, 7, 8, 9, 10):
    pts = rng.integers(0, 100, (n, 2))
    dist = [[int(np.hypot(*(pts[i]-pts[j]))) for j in range(n)] for i in range(n)]
    t = time.perf_counter(); opt = tsp_brute(dist); ms = (time.perf_counter() - t) * 1e3
    ratio = f"{ms/prev:5.1f}x" if prev else "    -"
    print(f"    n={n:>2}: tours={math.factorial(n-1):>7}, {ms:8.2f} ms ({ratio} vs prev), optimum={opt}")
    if n == 10: check = (opt, held_karp(dist))
    prev = ms
print(f"    check n=10: brute force optimum = {check[0]}, Held-Karp DP = {check[1]}, agree = {check[0] == check[1]}")
print("    takeaway: shortest path (P) stays in ms at n=400; TSP (NP-hard) brute force reaches minutes by n=13 (estimate from the measured time per tour, not run).")
