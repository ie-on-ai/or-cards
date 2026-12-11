"""Card 15: 1 depot, N stops, 2 carriers (vehicles) with a load capacity. Each stop needs a delivery (demand).
Decide which carrier serves which stops and in what order, to minimise total distance.
Variables: for every stop, which vehicle and which position. Constraint: load on a vehicle <= CAP.
Objective: sum of (rounded) straight-line distances over both routes, starting and ending at the depot.
Solver limit: the routing search runs for at most SECS seconds per strategy (OR-Tools has no memory option); if it ends
with no solution the script prints ERROR and exits 1. The exact checks (Held-Karp, brute force) are plain Python on
fixed small instances. After the results a "검증" section prints PASS/FAIL lines; any FAIL exits with status 1."""
import itertools, random, sys, time
from ortools.constraint_solver import pywrapcp, routing_enums_pb2 as enums

SECS = 5                                  # routing search time limit per strategy (seconds); OR-Tools has no memory limit
CAP = 0                                   # set per instance in the main block
def instance(n, seed=7):                       # synthetic: depot at index 0, integer coordinates, demands 1..5
    r = random.Random(seed); xy = [(50, 50)] + [(r.randint(0, 100), r.randint(0, 100)) for _ in range(n)]
    dem = [0] + [r.randint(1, 5) for _ in range(n)]
    d = [[round(((a[0]-b[0])**2 + (a[1]-b[1])**2) ** .5) for b in xy] for a in xy]
    return d, dem

def solve(d, dem, first, local, secs=SECS):
    m = pywrapcp.RoutingIndexManager(len(d), 2, 0); R = pywrapcp.RoutingModel(m)
    cb = R.RegisterTransitCallback(lambda i, j: d[m.IndexToNode(i)][m.IndexToNode(j)])
    R.SetArcCostEvaluatorOfAllVehicles(cb)
    dm = R.RegisterUnaryTransitCallback(lambda i: dem[m.IndexToNode(i)])
    R.AddDimensionWithVehicleCapacity(dm, 0, [CAP, CAP], True, "load")          # load <= CAP on each vehicle
    p = pywrapcp.DefaultRoutingSearchParameters()
    p.first_solution_strategy = getattr(enums.FirstSolutionStrategy, first)
    p.local_search_metaheuristic = getattr(enums.LocalSearchMetaheuristic, local)
    p.time_limit.seconds = secs
    t = time.time(); s = R.SolveWithParameters(p); wall = time.time() - t
    if s is None:
        print(f"ERROR: routing search found no solution within {secs} s ({first}+{local})"); sys.exit(1)
    routes = []
    for v in range(2):
        i, rt = R.Start(v), []
        while not R.IsEnd(i): rt.append(m.IndexToNode(i)); i = s.Value(R.NextVar(i))
        routes.append(rt + [0])
    return s.ObjectiveValue(), routes, wall

def route_len(d, r): return sum(d[a][b] for a, b in zip([0] + r, r + [0])) if r else 0
def brute(d, dem):                              # every order of all stops, cut into 2 routes at every position
    n, best = len(d) - 1, (10**9, None)
    for p in itertools.permutations(range(1, n + 1)):
        for k in range(n + 1):
            a, b = list(p[:k]), list(p[k:])
            if sum(dem[i] for i in a) <= CAP and sum(dem[i] for i in b) <= CAP:
                c = route_len(d, a) + route_len(d, b)
                if c < best[0]: best = (c, (a, b))
    return best
def exact_dp(d, dem, cap):                      # Held-Karp: cheapest tour of every stop subset, then best split in 2
    n, INF = len(d) - 1, 10**9; dp = {}
    for j in range(n): dp[(1 << j, j)] = d[0][j + 1]
    for S in range(1, 1 << n):
        for j in range(n):
            if (S, j) in dp:
                for k in range(n):
                    if not S >> k & 1:
                        key = (S | 1 << k, k); v = dp[(S, j)] + d[j + 1][k + 1]
                        if v < dp.get(key, INF): dp[key] = v
    tour = {0: 0}
    for S in range(1, 1 << n): tour[S] = min(dp[(S, j)] + d[j + 1][0] for j in range(n) if (S, j) in dp)
    load = lambda S: sum(dem[i + 1] for i in range(n) if S >> i & 1)
    full = (1 << n) - 1
    return min(tour[S] + tour[full ^ S] for S in range(full + 1) if load(S) <= cap and load(full ^ S) <= cap)

def audit(d, dem, routes, cost):
    """The returned routes against the model: every stop once, each route starts and ends at the depot,
    load <= CAP on each vehicle, and the distance along the routes equals the reported cost."""
    n = len(d) - 1
    stops = sorted(i for r in routes for i in r if i != 0)
    return (stops == list(range(1, n + 1)) and all(r[0] == 0 and r[-1] == 0 for r in routes)
            and all(sum(dem[i] for i in r) <= CAP for r in routes)
            and sum(route_len(d, r[1:-1]) for r in routes) == cost)

if __name__ == "__main__":
    verdicts, failed = [], []
    def check(name, ok):
        verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
        if not ok: failed.append(name)
    for n in (8, 12):
        d, dem = instance(n); CAP = -(-sum(dem) * 6 // 10)      # capacity = 60 % of total demand: binding
        print(f"--- {n} stops, total demand {sum(dem)}, capacity {CAP} per vehicle")
        found = []
        for first, local in (("PATH_CHEAPEST_ARC", "GUIDED_LOCAL_SEARCH"), ("SAVINGS", "TABU_SEARCH")):
            c, r, w = solve(d, dem, first, local); print(f"OR-Tools {first}+{local}: {c:.0f} {r} ({w:.1f}s)")
            found.append((first, local, c, r))
        t = time.time(); ex = exact_dp(d, dem, CAP); print(f"exact (Held-Karp over subsets): {ex} ({time.time()-t:.1f}s)")
        bf = None
        if n == 8: t = time.time(); bf = brute(d, dem); print(f"brute force all orders+splits: {bf[0]} {bf[1]} ({time.time()-t:.1f}s)")
        for first, local, c, r in found:
            check(f"{n} stops {first}+{local}: routes feasible, every stop once, load <= capacity, distance = cost (exact)", audit(d, dem, r, c))
            check(f"{n} stops {first}+{local}: cost = Held-Karp optimum (exact, integer distances)", c == ex)
        if bf: check(f"{n} stops brute force = Held-Karp (exact)", bf[0] == ex)
    print("\n== 검증 ==")
    print("\n".join(verdicts))
    if failed:
        print(f"{len(failed)} check(s) failed")
        sys.exit(1)
