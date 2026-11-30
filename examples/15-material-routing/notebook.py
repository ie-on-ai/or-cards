# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # 카드 15. 자재 운반 경로 (OR-Tools routing)
#
# 이 노트북은 요약(`summaries/15.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 정류장과 수요는 이 예제를 위해 만든 합성 값이며 실제 데이터가 아닙니다. 풀이 셀은 전략마다 5초 시간 제한을 쓰므로 모두 합쳐 20초쯤 걸립니다.
#
# ## 문제
# 운반 차량이나 AMR이 늦게 도착하거나 빈 채로 다닙니다. 정해야 할 것은 어느 차량이 어느 정류장을 맡고, 어떤 순서로 도는가입니다. 적재 한도가 있어서 한 차량이 모든 정류장을 다 맡을 수 없습니다. 경로가 길면 이동 시간과 에너지가 늘고, 늦은 배달이 생깁니다.

# %% [markdown]
# ## 모델
# - 결정 변수: 정류장마다 어느 차량이 서비스하는지, 그리고 그 차량 경로에서의 순서.
# - 목적: 두 경로의 총 이동 거리 최소화. 각 경로는 출발지(depot)에서 시작해 depot으로 돌아옵니다.
# - 제약: 차량의 적재량 합이 용량(capacity) 이하. 정류장은 정확히 한 번 방문합니다.
# - OR 분류: vehicle routing problem(VRP). 정류장 하나에 차량 하나면 TSP이고, 차량 여러 대와 용량이 붙으면 capacitated VRP입니다.
#
# 예제 데이터는 이 예제를 위해 만든 합성 데이터입니다.
# - 난수 seed 7, depot 좌표 (50, 50), 정류장 좌표는 0-100 사이 정수, 수요(demand)는 1-5, 거리는 반올림한 직선 거리입니다.
# - 차량 2대. 용량은 총 수요의 60%로 잡아 제약이 실제로 작동하게 했습니다.
# - 정류장 8개: 총 수요 23, 차량당 용량 14.
# - 정류장 12개: 총 수요 34, 차량당 용량 21.
#
# ### 입력 자료
# depot은 (50, 50)입니다. 거리는 좌표 사이 직선 거리를 반올림한 정수입니다(단위: 거리 단위).
#
# | 정류장 $i$ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
# |---|---:|---:|---:|---:|---:|---:|---:|---:|
# | 좌표 $(x, y)$ | (41, 19) | (50, 83) | (6, 9) | (68, 12) | (46, 74) | (7, 64) | (27, 4) | (11, 55) |
# | 수요 $q_i$ (단위/회), 8개 문제 | 4 | 1 | 2 | 1 | 5 | 4 | 1 | 5 |
#
# 12개 문제는 정류장 9-12가 (53, 8), (30, 11), (70, 54), (7, 72)로 늘고, 수요는 정류장 1-12가 차례로 1, 2, 5, 1, 5, 5, 4, 1, 2, 1, 5, 2입니다(같은 씨앗이라 좌표는 앞 8개가 같습니다).
#
# ### 수식
# 차량 $v \in \{1, 2\}$, 정류장 집합 $S = \{1, \dots, n\}$, depot $0$입니다.
#
# $$
# \begin{aligned}
# \min_{x,\,u} \quad & \sum_{v} \sum_{i \ne j} d_{ij}\, x_{ijv} && \text{(total distance)} \\
# \text{s.t.} \quad & \sum_{v} \sum_{j \ne i} x_{ijv} = 1 && \forall\, i \in S \quad \text{(visit once)} \\
# & \sum_{j \ne i} x_{ijv} = \sum_{j \ne i} x_{jiv} && \forall\, i,\, v \quad \text{(flow)} \\
# & \sum_{j \in S} x_{0jv} \le 1 && \forall\, v \quad \text{(one trip per vehicle)} \\
# & x_{ijv} = 1 \;\Rightarrow\; u_j = u_i + q_i && \forall\, i \in \{0\} \cup S,\ j \in S,\ v \quad \text{(load accumulation)} \\
# & x_{i0v} = 1 \;\Rightarrow\; u_i + q_i \le Q && \forall\, i \in S,\ v \quad \text{(load on the way back)} \\
# & u_0 = 0, \quad 0 \le u_i \le Q && \forall\, i \quad \text{(capacity)} \\
# & x_{ijv} \in \{0, 1\} && \text{(binary)}
# \end{aligned}
# $$
#
# 여기서
# - $d_{ij}$는 반올림한 직선 거리, $q_i$는 정류장 $i$의 수요, $Q$는 차량당 용량(총 수요의 60%를 올림한 값: 8개 문제 14, 12개 문제 21)입니다.
# - $x_{ijv}$는 차량 $v$가 $i$ 다음에 $j$로 가면 1인 이진 변수이고, $u_i$는 차량이 정류장 $i$에 도착하기 전까지 실은 수요의 누계입니다. depot으로 돌아오는 마지막 구간에서는 $u$가 그 차량의 총 적재량이므로 용량 $Q$ 이하여야 합니다.
# - OR-Tools는 위 이진 변수 대신 정류장마다 "다음 정류장" 변수(`NextVar`)를 둡니다. 같은 문제를 다르게 적은 것이며, 아래 코드의 `RoutingIndexManager`(차량 2대, depot 0), 호 비용 `d`, 누적량 차원 `"load"`(상한 $Q$)가 각각 목적식, 방문 제약과 흐름 제약, 용량 제약에 해당합니다.
# - 수식 블록은 모델을 설명하는 것이고, OR-Tools는 이 식을 풀지 않고 경로 탐색 휴리스틱으로 해를 찾습니다. 그래서 아래 검증에서 정확한 방법과 대조합니다.
#
# 도구: OR-Tools routing 9.15.6755, Python 3.12.12. 라이선스는 Apache-2.0입니다(작성 때의 solver 조사 기준). 첫 해(first solution) 전략과 개선(local search) 전략을 두 조합으로 시험했습니다. PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH, SAVINGS + TABU_SEARCH. 각각 5초 시간 제한입니다(OR-Tools routing에는 메모리 한도 옵션이 없습니다). 시간 안에 해를 찾지 못하면 `ERROR`를 찍고 비정상 종료합니다. OR-Tools routing은 휴리스틱입니다. 최적이라는 증명을 주지 않습니다. 공식 문서도 최적이 아닌 해를 반환할 수 있다고 적고 있습니다(https://developers.google.com/optimization/routing, 2026-11-14 확인).

# %%
import itertools, random, sys
from ortools.constraint_solver import pywrapcp, routing_enums_pb2 as enums

def instance(n, seed=7):
    """합성 데이터: 0번이 depot, 정류장은 0-100 정수 좌표, 수요는 1-5."""
    r = random.Random(seed)
    xy = [(50, 50)] + [(r.randint(0, 100), r.randint(0, 100)) for _ in range(n)]
    dem = [0] + [r.randint(1, 5) for _ in range(n)]
    d = [[round(((a[0]-b[0])**2 + (a[1]-b[1])**2) ** .5) for b in xy] for a in xy]   # 반올림한 직선 거리
    return d, dem

def capacity(dem):
    return -(-sum(dem) * 6 // 10)        # 총 수요의 60%: 용량 제약이 실제로 작동합니다

for n in (8, 12):
    d, dem = instance(n)
    print(f"정류장 {n}개: 총 수요 {sum(dem)}, 차량당 용량 {capacity(dem)}")

# %% [markdown]
# ## 풀기
# 정류장 사이 거리를 비용으로, 정류장의 수요를 "load"라는 누적량으로 등록하고 차량마다 용량 상한을 겁니다. 첫 해 전략과 개선 전략을 바꿔 가며 같은 모델을 풉니다.

# %%
SECS = 5                                 # 전략마다 탐색 시간 제한(초)

def solve(d, dem, cap, first, local, secs=SECS):
    m = pywrapcp.RoutingIndexManager(len(d), 2, 0)          # 정류장 + depot, 차량 2대, depot = 0
    R = pywrapcp.RoutingModel(m)
    cb = R.RegisterTransitCallback(lambda i, j: d[m.IndexToNode(i)][m.IndexToNode(j)])
    R.SetArcCostEvaluatorOfAllVehicles(cb)                  # 비용 = 이동 거리
    dm = R.RegisterUnaryTransitCallback(lambda i: dem[m.IndexToNode(i)])
    R.AddDimensionWithVehicleCapacity(dm, 0, [cap, cap], True, "load")   # 차량마다 적재량 <= 용량
    p = pywrapcp.DefaultRoutingSearchParameters()
    p.first_solution_strategy = getattr(enums.FirstSolutionStrategy, first)
    p.local_search_metaheuristic = getattr(enums.LocalSearchMetaheuristic, local)
    p.time_limit.seconds = secs
    s = R.SolveWithParameters(p)
    if s is None:                                           # 시간 안에 해를 못 찾으면 부분 결과를 내지 않습니다
        print(f"ERROR: routing search found no solution within {secs} s ({first}+{local})")
        sys.exit(1)
    routes = []
    for v in range(2):
        i, rt = R.Start(v), []
        while not R.IsEnd(i):
            rt.append(m.IndexToNode(i))
            i = s.Value(R.NextVar(i))
        routes.append(rt + [0])
    return s.ObjectiveValue(), routes

STRATEGIES = (("PATH_CHEAPEST_ARC", "GUIDED_LOCAL_SEARCH"), ("SAVINGS", "TABU_SEARCH"))

# %% [markdown]
# ## 결과
# 정류장 8개: 최적 총 거리는 324입니다. 두 전략 모두 324를 찾았습니다. PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH의 경로는 [0, 4, 1, 7, 3, 8, 0]과 [0, 6, 2, 5, 0]입니다(0이 depot). SAVINGS + TABU_SEARCH는 [0, 8, 3, 7, 1, 4, 0]과 [0, 5, 2, 6, 0]입니다. 둘은 같은 경로를 반대 방향으로 돈 것입니다.
#
# 정류장 12개: 최적 총 거리는 331입니다. 두 전략 모두 331입니다. 첫 전략의 경로는 [0, 11, 4, 9, 7, 3, 10, 1, 0]과 [0, 5, 2, 12, 6, 8, 0]입니다. 두 번째 전략은 [0, 1, 10, 3, 7, 9, 4, 11, 0]과 [0, 8, 6, 12, 2, 5, 0]입니다. 두 경로 쌍은 서로 반대 방향이라 길이가 같습니다.
#
# GUIDED_LOCAL_SEARCH는 항상 시간 제한을 다 쓰므로 걸린 시간은 문제의 난이도를 말해 주지 않습니다. 두 번째 전략이 0.1초에 끝난 이유는 조사하지 않았습니다.

# %%
found = {}
for n in (8, 12):
    d, dem = instance(n)
    cap = capacity(dem)
    print(f"--- 정류장 {n}개, 총 수요 {sum(dem)}, 차량당 용량 {cap}")
    for first, local in STRATEGIES:
        cost, routes = solve(d, dem, cap, first, local)
        found[(n, first, local)] = (cost, routes)
        print(f"OR-Tools {first}+{local}: {cost:.0f} {routes}")

# %% [markdown]
# ## 검증
# - 정류장 8개: 8! = 40,320가지 방문 순서와 9개의 분할 위치를 전부 시험하는 전수 탐색(brute force)이 324를 냈습니다. 정류장 부분집합에 대한 정확한 동적계획법(Held-Karp 후 두 부분집합으로 분할)도 324입니다.
# - 정류장 12개: 12!은 너무 커서 전수 탐색은 하지 않았습니다. 동적계획법은 331입니다.
# - 결과: 324 대 324 대 324 대 324(8개), 331 대 331 대 331(12개). 일치합니다.
#
# 아래 두 번째 셀은 이 비교를 `PASS`/`FAIL` 한 줄씩으로 찍습니다. 거리가 정수라 허용오차 없이 정확히 같은지 봅니다. 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다. 비용만이 아니라 반환된 경로 자체도 검사합니다. 모든 정류장이 정확히 한 번 나오고, 경로가 depot에서 시작해 depot으로 끝나며, 차량의 적재량이 용량 이하이고, 경로를 따라 더한 거리가 보고된 비용과 같아야 합니다.

# %%
def route_len(d, r):
    return sum(d[a][b] for a, b in zip([0] + r, r + [0])) if r else 0

def brute(d, dem, cap):
    """모든 방문 순서를 늘어놓고, 모든 위치에서 둘로 잘라 두 차량에 나눠 줍니다."""
    n, best = len(d) - 1, (10**9, None)
    for p in itertools.permutations(range(1, n + 1)):
        for k in range(n + 1):
            a, b = list(p[:k]), list(p[k:])
            if sum(dem[i] for i in a) <= cap and sum(dem[i] for i in b) <= cap:
                c = route_len(d, a) + route_len(d, b)
                if c < best[0]:
                    best = (c, (a, b))
    return best

def exact_dp(d, dem, cap):
    """Held-Karp: 정류장 부분집합마다 가장 짧은 순회를 구한 뒤, 두 부분집합으로 가르는 최선을 찾습니다."""
    n, INF = len(d) - 1, 10**9
    dp = {}
    for j in range(n):
        dp[(1 << j, j)] = d[0][j + 1]
    for S in range(1, 1 << n):
        for j in range(n):
            if (S, j) in dp:
                for k in range(n):
                    if not S >> k & 1:
                        key = (S | 1 << k, k)
                        v = dp[(S, j)] + d[j + 1][k + 1]
                        if v < dp.get(key, INF):
                            dp[key] = v
    tour = {0: 0}
    for S in range(1, 1 << n):
        tour[S] = min(dp[(S, j)] + d[j + 1][0] for j in range(n) if (S, j) in dp)
    load = lambda S: sum(dem[i + 1] for i in range(n) if S >> i & 1)
    full = (1 << n) - 1
    return min(tour[S] + tour[full ^ S] for S in range(full + 1) if load(S) <= cap and load(full ^ S) <= cap)

for n in (8, 12):
    d, dem = instance(n)
    cap = capacity(dem)
    print(f"정류장 {n}개: 동적계획법 {exact_dp(d, dem, cap)}")
    if n == 8:
        print(f"정류장 {n}개: 전수 탐색 {brute(d, dem, cap)[0]}")

# %%
def audit(d, dem, cap, routes, cost):
    """반환된 경로를 모델에 대 봅니다: 모든 정류장 한 번씩, depot에서 시작해 depot에서 끝, 적재량 <= 용량, 거리 합 = 비용."""
    n = len(d) - 1
    stops = sorted(i for r in routes for i in r if i != 0)
    return (stops == list(range(1, n + 1)) and all(r[0] == 0 and r[-1] == 0 for r in routes)
            and all(sum(dem[i] for i in r) <= cap for r in routes)
            and sum(route_len(d, r[1:-1]) for r in routes) == cost)

failed = []

def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok:
        failed.append(name)

for n in (8, 12):
    d, dem = instance(n)
    cap = capacity(dem)
    ex = exact_dp(d, dem, cap)
    for first, local in STRATEGIES:
        cost, routes = found[(n, first, local)]
        check(f"{n} stops {first}+{local}: routes feasible, every stop once, load <= capacity, distance = cost (exact)", audit(d, dem, cap, routes, cost))
        check(f"{n} stops {first}+{local}: cost = Held-Karp optimum (exact, integer distances)", cost == ex)
    if n == 8:
        check(f"{n} stops brute force = Held-Karp (exact)", brute(d, dem, cap)[0] == ex)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 두 휴리스틱이 모두 정확한 최적(8개 문제 324, 12개 문제 331)을 찾았고 경로도 모델 제약을 지킵니다. 이 크기에서는 휴리스틱을 믿어도 되는지를 정확한 방법으로 확인할 수 있었다는 뜻입니다. 정류장이 훨씬 늘면 정확한 방법은 쓸 수 없고 이런 확인도 할 수 없습니다. 그때는 휴리스틱의 해가 최적이라는 보장 없이 쓰게 됩니다.

# %% [markdown]
# ## 한계
# - 일치는 작은 문제에서 얻은 증거이며 보장이 아닙니다. 휴리스틱은 다른 문제에서 최적을 놓칠 수 있습니다.
# - 이 정도 크기에서는 OR-Tools가 필요하지 않습니다. 정확한 동적계획법이 12개 정류장을 0.0초에 풉니다. OR-Tools가 의미 있는 것은 정류장이 수백 개일 때입니다. 그 크기는 이 예제에서 시험하지 않았습니다.
# - 시간창(time window), 수거와 배달이 섞인 경우, 여러 depot은 모델에 없습니다. 용량 제약만 있습니다.
# - 거리는 반올림한 직선 거리입니다. 실제 통로, 일방통행, 혼잡은 반영하지 않았습니다.
# - 합성 데이터 두 개뿐입니다. 시드를 바꿔 반복하지 않았습니다.
# - GPU solver인 NVIDIA cuOpt(Apache-2.0, 26.10.01)는 아주 큰 문제에서만 의미가 있습니다. NVIDIA GPU가 필요하다고 보이지만(CPU 전용 모드는 README에서 찾지 못했습니다, 추정) 직접 확인하지 않았고 이 예제에서 시험하지 않았습니다.
#
# ## 벤치마크 문장
# Mittelmann 벤치마크(plato.asu.edu/bench.html, 2026-11-14 확인)는 크고 어려운 문제를 푸는 속도를 비교하며, 이 예제 크기에서는 도구 사이 차이가 없습니다. 이 페이지의 항목에서 OR-Tools는 LP solver(GLOP, PDLP)로만 나오고, 경로 문제(vehicle routing) solver를 비교하는 항목은 확인하지 못했습니다. TSP와 CVRP 항목은 있으나 OR-Tools routing이 들어 있는지는 확인하지 않았습니다.
#
# ## 교육자료
# - 제목: "Vehicle Routing", MIT ESD.260J/15.770/1.260 Logistics Systems, Lecture 23. 저자: Chris Caplice(MIT Center for Transportation and Logistics), 2006년 11월.
# - URL: https://ocw.mit.edu/courses/esd-260j-logistics-systems-fall-2006/80e2e998f1048e857b995376b03c8a13_lect23.pdf (PDF 메타데이터의 제목은 "MRP"로 잘못 적혀 있고, 내용은 vehicle routing입니다).
# - 라이선스: OCW 과정 페이지에서 CC BY-NC-SA 4.0으로 연결됩니다(https://creativecommons.org/licenses/by-nc-sa/4.0/). 슬라이드에는 "(c) Chris Caplice, MIT"가 있고, 일부 그림은 "Adapted from Goentzel 2004"입니다.
# - 가르치는 부분: 2-24쪽. 2쪽 문제 유형(최단 경로, 수송, TSP, VRP), 7-8쪽 TSP 휴리스틱(nearest neighbour, insertion, 2-opt), 9-12쪽 VRP 정의, 13-18쪽 sweep, 19-20쪽 Clarke-Wright savings(고객 4곳, 용량 3의 손계산 예), 24쪽 확장(시간창, pickup and delivery, 다중 depot). 시간창은 이름만 나오고 가르치지 않습니다. 시간창 카드는 다른 자료가 필요합니다.
# - 인용:
#   1. "Find minimum cost tours from single origin to multiple destinations using multiple vehicles" (9쪽)
#   2. "Start at any node and connect tour to closest adjacent node" (8쪽)
#   3. "Savings = c0i + cj0 – cij" (19-20쪽, 20쪽의 예: S(2,3) = 15 + 19 – 12 = 22)
# - 보조 자료: MIT 15.053 Lecture 17 "Networks 3: Traveling salesman problem" (2013년 4월 25일), https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/ad6650acdf97013e60e559903d8d25fa_MIT15_053S13_lec17.pdf. TSP 휴리스틱만 다루며 VRP는 없습니다. CC BY-NC-SA 4.0.
# - 도구 자체 페이지: https://developers.google.com/optimization/routing, https://developers.google.com/optimization/routing/routing_options, https://developers.google.com/optimization/routing/cvrp.
