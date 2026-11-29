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
# # 카드 14. 네트워크 흐름: 배정, 수송, 최단 경로
#
# 이 노트북은 요약(`summaries/14.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 가상 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 현장에는 "어느 작업을 어느 설비에 맡길까", "어느 창고의 로트를 어느 라인에 보낼까", "어느 경로가 가장 싸거나 짧을까"라는 질문이 늘 있습니다. 세 질문 모두 선택지가 조금만 늘어도 사람이 모든 조합을 따져 볼 수 없습니다. 이 카드는 세 질문을 하나의 틀, 곧 점(node)과 선(arc)으로 된 흐름 문제로 푸는 방법을 다룹니다. 이 틀의 장점은 답이 항상 정수로 나온다는 점입니다.

# %% [markdown]
# ## 모델
# 세 개의 작은 예제입니다.
#
# (a) 배정(assignment). 작업 6개와 설비 6대가 있습니다. 작업 j를 설비 m에 맡기는 데 걸리는 시간(분)은 10 이상 59 이하의 정수이고, `numpy.random.default_rng(7).integers(10, 60, (6, 6))`으로 만든 행렬입니다. 각 작업은 설비 하나, 각 설비는 작업 하나만 받습니다. 목적은 총 시간 최소화입니다.
#
# (b) 수송(min-cost flow). 공급 지점 2곳과 수요 지점 3곳입니다. 지점 0은 40, 지점 1은 30을 공급하고, 지점 2, 3, 4는 각각 20, 30, 20을 필요로 합니다. 경로는 아래 6개이고 (출발, 도착, 용량, 단위 비용)입니다: (0, 2, 25, 4), (0, 3, 25, 6), (0, 4, 25, 9), (1, 2, 20, 5), (1, 3, 30, 3), (1, 4, 20, 7). 목적은 총 비용 최소화입니다.
#
# (c) 최단 경로. 설비 사이의 거리(미터)가 붙은 무방향 그래프입니다. 간선은 S-A 7, S-B 9, S-F 14, A-B 10, A-C 15, B-C 11, B-F 2, C-D 6, F-D 9이고, S에서 D까지 가장 짧은 길을 찾습니다.
#
# 분류: 배정, 수송, 최단 경로는 모두 최소 비용 흐름(min-cost flow)의 특수한 경우입니다. 공급, 수요, 용량이 정수이면 기저해가 정수입니다. 세 문제 모두 LP로 적을 수 있고, 아래 세 수식은 같은 틀(노드마다 균형 식 하나)입니다.
#
# OR-Tools는 비용과 용량이 정수여야 합니다. 소수는 정수로 환산(스케일)해야 합니다. 사용한 Python API에서는 전용 최단 경로 함수를 찾지 못해, 최단 경로는 1단위 흐름을 보내는 min-cost flow로 풀었습니다. 다른 경로가 있는지는 찾아보지 않았습니다.

# %% [markdown]
# ## (a) 배정
# ### 입력 자료
# 작업 j를 설비 k에 맡기는 시간 $t_{jk}$ (분). 행은 작업 0~5, 열은 설비 0~5입니다.
#
# | 작업 \ 설비 | 0 | 1 | 2 | 3 | 4 | 5 |
# |---|---:|---:|---:|---:|---:|---:|
# | 0 | 57 | 41 | 44 | 54 | 38 | 48 |
# | 1 | 51 | 21 | 12 | 25 | 24 | 53 |
# | 2 | 55 | 10 | 34 | 51 | 16 | 49 |
# | 3 | 15 | 33 | 50 | 25 | 27 | 23 |
# | 4 | 45 | 22 | 59 | 32 | 33 | 35 |
# | 5 | 39 | 37 | 35 | 59 | 50 | 49 |
#
# ### 수식
# $$
# \begin{aligned}
# \min_{x}\quad & \sum_{j}\sum_{k} t_{jk}\, x_{jk} && \text{(total minutes)} \\
# \text{s.t.}\quad & \sum_{k} x_{jk} = 1 && \forall\, j \quad \text{(job\_j)} \\
# & \sum_{j} x_{jk} = 1 && \forall\, k \quad \text{(machine\_k)} \\
# & 0 \le x_{jk} \le 1 && \forall\, j, k \quad \text{(bounds)}
# \end{aligned}
# $$
#
# 여기서 $j$는 작업, $k$는 설비(각각 0~5), $t_{jk}$는 위 표의 시간(분), $x_{jk}$는 결정 변수로 작업 $j$를 설비 $k$에 맡기면 1, 아니면 0입니다. 변수를 0과 1 사이의 연속값으로 풀어도(LP) 답이 0 또는 1로 나오는 것이 흐름 구조의 성질이며, 검증에서 확인합니다. 제약 이름 `job_j`, `machine_k`는 아래 코드의 제약 이름과 같습니다.

# %%
import sys
import tempfile
import warnings
from itertools import permutations
from pathlib import Path

import numpy as np
import networkx as nx
import discopt.modeling as dm
import highspy
from ortools.graph.python import linear_sum_assignment, min_cost_flow

# 변수에 대한 discopt의 경고 한 가지만 끕니다. 모델은 바뀌지 않습니다.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9       # 아래 검증의 허용오차
LIMIT = 60.0     # discopt, HiGHS 호출 한 번에 허용하는 시간(초). 카드 규모에서는 1초 미만입니다.
# OR-Tools의 배정과 min-cost flow에는 시간 옵션이 없습니다. 다항 시간 알고리즘이고 카드 규모가 작습니다.


def stop(message):
    """최적해가 아닌 상태로 끝난 풀이기의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message)
    sys.exit(1)


def solved(model, what):
    r = model.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt on {what} did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return r


def scalar(r, v):
    return float(np.asarray(r.value(v)).ravel()[0])


t = np.random.default_rng(7).integers(10, 60, size=(6, 6))   # t_jk: 작업 j를 설비 k에 맡기는 분
N = range(6)
print("cost matrix (minutes; rows = jobs 0 to 5, columns = machines 0 to 5):")
for row in t:
    print("   ", " ".join(f"{int(v):2d}" for v in row))

ma = dm.Model("assign")
x = ma.continuous("x", shape=(6, 6), lb=0, ub=1)                                       # 0 <= x_jk <= 1  (bounds)
ma.minimize(dm.sum(lambda j: dm.sum(lambda k: t[j, k] * x[j, k], over=N), over=N))     # min sum t_jk x_jk
for j in N:
    ma.subject_to(dm.sum(lambda k: x[j, k], over=N) == 1, name=f"job_{j}")             # (job_j)
for k in N:
    ma.subject_to(dm.sum(lambda j: x[j, k], over=N) == 1, name=f"machine_{k}")         # (machine_k)
ra = solved(ma, "assignment")
XA = np.asarray(ra.value(x)).reshape(6, 6)
mine = [int(v) for v in XA.argmax(axis=1)]
print(f"(a) discopt assignment {ra.status.upper()}: job->machine {mine}  total = {round(ra.objective)}")
print("    chosen minutes per job:", [int(t[j, mine[j]]) for j in N])

# %% [markdown]
# ## (b) 수송
# 지점 0, 1이 창고, 지점 2, 3, 4가 라인입니다. 공급은 양수, 수요는 음수로 적습니다.
#
# ### 입력 자료
# | 경로 $a$ | 출발 | 도착 | 용량 $\mathit{cap}_a$ (로트) | 단위 비용 $c_a$ (가상 단위/로트) |
# |---|---:|---:|---:|---:|
# | 0 | 0 | 2 | 25 | 4 |
# | 1 | 0 | 3 | 25 | 6 |
# | 2 | 0 | 4 | 25 | 9 |
# | 3 | 1 | 2 | 20 | 5 |
# | 4 | 1 | 3 | 30 | 3 |
# | 5 | 1 | 4 | 20 | 7 |
#
# 지점별 공급 $s_u$ (로트): 지점 0은 40, 지점 1은 30, 지점 2는 −20, 지점 3은 −30, 지점 4는 −20.
#
# ### 수식
# $$
# \begin{aligned}
# \min_{f}\quad & \sum_{a \in A} c_a\, f_a && \text{(total cost)} \\
# \text{s.t.}\quad & \sum_{a:\, \mathrm{tail}(a)=u} f_a - \sum_{a:\, \mathrm{head}(a)=u} f_a = s_u && \forall\, u \quad \text{(balance\_u)} \\
# & 0 \le f_a \le \mathit{cap}_a && \forall\, a \in A \quad \text{(capacity)}
# \end{aligned}
# $$
#
# 여기서 $A$는 경로 집합, $u$는 지점이고, $\mathrm{tail}(a)$와 $\mathrm{head}(a)$는 경로 $a$의 출발과 도착 지점입니다. $f_a$는 결정 변수로 경로 $a$로 보내는 로트 수, $c_a$는 단위 비용, $\mathit{cap}_a$는 용량, $s_u$는 지점 $u$의 공급(수요는 음수)입니다. 지점 $u$에서 나가는 양에서 들어오는 양을 뺀 값이 공급과 같다는 뜻입니다. 제약 이름 `balance_u`는 코드의 제약 이름과 같고, `capacity`는 변수의 상한 `ub`입니다.

# %%
arcs = [(0, 2, 25, 4), (0, 3, 25, 6), (0, 4, 25, 9), (1, 2, 20, 5), (1, 3, 30, 3), (1, 4, 20, 7)]  # 출발, 도착, 용량, 단위 비용
s = [40, 30, -20, -30, -20]                      # s_u: 지점별 공급(수요는 음수)
A = range(len(arcs))

mb = dm.Model("transport")
f = [mb.continuous(f"f_{u}_{v}", lb=0, ub=cap) for u, v, cap, _ in arcs]               # 0 <= f_a <= cap_a  (capacity)
mb.minimize(dm.sum(lambda a: arcs[a][3] * f[a], over=A))                               # min sum c_a f_a
for u in range(5):
    out = [a for a in A if arcs[a][0] == u]
    inn = [a for a in A if arcs[a][1] == u]
    mb.subject_to(sum((f[a] for a in out), 0) - sum((f[a] for a in inn), 0) == s[u], name=f"balance_{u}")   # (balance_u)
rb = solved(mb, "transport")
flow_b = [scalar(rb, f[a]) for a in A]
print(f"(b) discopt min-cost flow {rb.status.upper()}: cost = {round(rb.objective)}")
print("    flows:", {(arcs[a][0], arcs[a][1]): round(flow_b[a]) for a in A if flow_b[a] > 0.5})

# %% [markdown]
# ## (c) 최단 경로
# 설비 사이 거리가 붙은 무방향 그래프에서 S에서 D까지 가장 짧은 길을 찾습니다. 간선마다 양방향 경로 두 개를 만들고, S에서 D로 1단위의 흐름을 보내는 문제로 풉니다.
#
# ### 입력 자료
# | 간선 | S-A | S-B | S-F | A-B | A-C | B-C | B-F | C-D | F-D |
# |---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
# | 거리 $w$ (m) | 7 | 9 | 14 | 10 | 15 | 11 | 2 | 6 | 9 |
#
# ### 수식
# $$
# \begin{aligned}
# \min_{y}\quad & \sum_{a \in A'} w_a\, y_a && \text{(total length)} \\
# \text{s.t.}\quad & \sum_{a:\, \mathrm{tail}(a)=u} y_a - \sum_{a:\, \mathrm{head}(a)=u} y_a = b_u && \forall\, u \quad \text{(balance\_u)} \\
# & 0 \le y_a \le 1 && \forall\, a \in A' \quad \text{(bounds)}
# \end{aligned}
# $$
#
# 여기서 $A'$는 간선마다 양방향 두 개씩 만든 경로 집합(18개), $w_a$는 경로 $a$의 거리(m), $y_a$는 결정 변수로 경로 $a$를 지나면 1, 아니면 0입니다. $b_u$는 출발 S에서 1, 도착 D에서 −1, 나머지 지점에서 0입니다. 제약 이름 `balance_u`는 코드의 제약 이름과 같습니다. 이 셀은 discopt로 풀고, NetworkX의 Dijkstra와 OR-Tools는 검증에서 보입니다.

# %%
edges = [("S", "A", 7), ("S", "B", 9), ("S", "F", 14), ("A", "B", 10), ("A", "C", 15), ("B", "C", 11),
         ("B", "F", 2), ("C", "D", 6), ("F", "D", 9)]
H = nx.Graph()
H.add_weighted_edges_from(edges)
darcs = [(u, v, w) for u, v, w in edges] + [(v, u, w) for u, v, w in edges]            # A': 간선마다 양방향
D = range(len(darcs))
mc = dm.Model("path")
y = [mc.continuous(f"y_{u}_{v}", lb=0, ub=1) for u, v, _ in darcs]                     # 0 <= y_a <= 1  (bounds)
mc.minimize(dm.sum(lambda a: darcs[a][2] * y[a], over=D))                              # min sum w_a y_a
for u in H.nodes:
    b = 1 if u == "S" else (-1 if u == "D" else 0)                                     # b_u
    out = [a for a in D if darcs[a][0] == u]
    inn = [a for a in D if darcs[a][1] == u]
    mc.subject_to(sum((y[a] for a in out), 0) - sum((y[a] for a in inn), 0) == b, name=f"balance_{u}")   # (balance_u)
rc = solved(mc, "shortest path")
y_val = [scalar(rc, y[a]) for a in D]
used = {(darcs[a][0], darcs[a][1]) for a in D if y_val[a] > 0.5}
path = ["S"]
while path[-1] != "D":
    path.append(next(v for (u, v) in used if u == path[-1]))
print(f"(c) discopt shortest path S->D as 1 unit of flow: {path} {round(rc.objective)}")

# %% [markdown]
# ## 결과
# (a) 배정: 작업 0~5를 설비 4, 2, 1, 5, 3, 0에 맡기는 것이 최적이고, 총 시간은 154분입니다. 고른 칸의 시간은 작업 0이 38분, 작업 1이 12분, 작업 2가 10분, 작업 3이 23분, 작업 4가 32분, 작업 5가 39분이고, 이를 더하면 154분입니다.
#
# (b) 수송: 최소 비용은 350입니다. 계획은 0→2에 20, 0→4에 20, 1→3에 30을 보내는 것입니다. 비용은 20 × 4 = 80, 20 × 9 = 180, 30 × 3 = 90이고 합이 350입니다. 지점 0은 40, 지점 1은 30을 모두 내보내고 세 수요를 모두 채웁니다.
#
# (c) 최단 경로: S-B-F-D이고 길이는 20입니다(9 + 2 + 9).

# %% [markdown]
# ## 검증
# 모든 검사는 허용오차 1e-9로 비교하고, 총합만이 아니라 모든 변수(배정의 36칸, 수송의 6개 경로, 최단 경로의 18개 경로)를 비교합니다. 경로 순서처럼 수가 아닌 값은 노드 순서가 같은지 봅니다. 출력은 검사 이름과 규칙만 보여 줍니다(잔차는 기계마다 달라 찍지 않습니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.
# - (a) 6! = 720개 순열을 모두 계산하는 전수 조사가 같은 배정 [4, 2, 1, 5, 3, 0]과 총 154분을 냈습니다. OR-Tools의 배정 풀이기도 같은 답이고, LP의 변수가 모두 0 또는 1입니다.
# - (b) NetworkX의 network simplex와 OR-Tools의 min-cost flow가 같은 비용 350을 냈고, 위의 손 계산도 350입니다. 단, 손 계산은 출력된 계획의 비용만 확인하며 최적성을 증명하지 않습니다. 모든 경로가 용량 안에 있고 모든 지점이 균형을 이룹니다.
# - (c) NetworkX Dijkstra가 S-B-F-D, 20을 냈습니다. 모든 단순 경로 중 가장 짧은 것도 S-B-F-D, 20입니다. OR-Tools로 간선마다 양방향 용량 1을 주고 1단위 흐름을 보낸 비용도 20입니다.
# - 세 문제의 모델을 내보낸 `.mps` 파일을 HiGHS(highspy)가 직접 풀어 독립 확인합니다. HiGHS에는 메모리 한도 옵션이 없어 시간 한도만 둡니다.

# %%
def highs_on_export(model, what):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "model.mps"
        model.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)       # HiGHS에는 메모리 한도 옵션이 없습니다
        h.readModel(str(path))
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            stop(f"HiGHS on the exported file of {what} did not reach an optimum (limit {LIMIT:g} s)")
        return h.getInfo().objective_function_value, np.array(h.getSolution().col_value)


# (a) 전수 조사: 720개 순열 모두의 총 시간을 계산해 가장 작은 것을 고릅니다.
best = min(permutations(N), key=lambda p: sum(t[j, p[j]] for j in N))
print(f"(a) brute force over 720 permutations: {list(best)}  total = {sum(t[j, best[j]] for j in N)}")
aa = linear_sum_assignment.SimpleLinearSumAssignment()
for j in N:
    for k in N:
        aa.add_arc_with_cost(j, k, int(t[j, k]))
status = aa.solve()
if status.name != "OPTIMAL":
    stop(f"OR-Tools assignment ended {status.name}")
ort_map = [aa.right_mate(j) for j in N]
print(f"(a) OR-Tools assignment {status.name}: job->machine {ort_map}  total = {aa.optimal_cost()}")

# (b) OR-Tools min-cost flow, NetworkX network simplex (NetworkX의 demand = -supply)
fo = min_cost_flow.SimpleMinCostFlow()
for u, v, cap, c in arcs:
    fo.add_arc_with_capacity_and_unit_cost(u, v, cap, c)
for u, su in enumerate(s):
    fo.set_node_supply(u, su)
status = fo.solve()
if status.name != "OPTIMAL":
    stop(f"OR-Tools min-cost flow ended {status.name}")
ort_flow = [fo.flow(i) for i in range(fo.num_arcs())]
print(f"(b) OR-Tools min-cost flow {status.name}: cost = {fo.optimal_cost()}")
print("    flows:", {(fo.tail(i), fo.head(i)): fo.flow(i) for i in range(fo.num_arcs()) if fo.flow(i)})
G = nx.DiGraph()
for u, su in enumerate(s):
    G.add_node(u, demand=-su)
for u, v, cap, c in arcs:
    G.add_edge(u, v, capacity=cap, weight=c)
nx_cost = nx.min_cost_flow_cost(G)
print("(b) NetworkX network simplex cost =", nx_cost)

# (c) Dijkstra, 모든 단순 경로 중 가장 짧은 것, 1단위 흐름을 보내는 OR-Tools min-cost flow
dij = nx.dijkstra_path(H, "S", "D")
dij_len = nx.dijkstra_path_length(H, "S", "D")
print("(c) NetworkX Dijkstra S->D:", dij, dij_len)
brute = min((sum(H[p[i]][p[i + 1]]["weight"] for i in range(len(p) - 1)), p) for p in nx.all_simple_paths(H, "S", "D"))
print("(c) all simple paths, cheapest:", brute[1], brute[0])
ids = {u: i for i, u in enumerate(H.nodes)}
g = min_cost_flow.SimpleMinCostFlow()
for u, v, w in edges:                       # 간선마다 양방향, 용량 1
    g.add_arc_with_capacity_and_unit_cost(ids[u], ids[v], 1, w)
    g.add_arc_with_capacity_and_unit_cost(ids[v], ids[u], 1, w)
g.set_node_supply(ids["S"], 1)
g.set_node_supply(ids["D"], -1)
if g.solve().name != "OPTIMAL":
    stop("OR-Tools shortest path ended non-optimal")
print("(c) OR-Tools min-cost flow with 1 unit:", g.optimal_cost())

# 내보낸 .mps 파일을 HiGHS가 직접 풉니다
ha, hxa = highs_on_export(ma, "assignment")
hb, hxb = highs_on_export(mb, "transport")
hc, hxc = highs_on_export(mc, "shortest path")

failed = []


def check(name, ok, rule=None):
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule or f'tol {TOL:g}'})")
    if not ok:
        failed.append(name)


close = lambda u, w: bool(np.all(np.abs(np.asarray(u, float) - np.asarray(w, float)) <= TOL * (1 + np.abs(np.asarray(w, float)))))
perm = np.zeros((6, 6)); perm[list(N), ort_map] = 1
check("(a) x is 0 or 1 in every cell, one machine per job and one job per machine",
      bool(np.all(np.abs(XA - XA.round()) <= TOL) and np.all(np.abs(XA.sum(0) - 1) <= TOL) and np.all(np.abs(XA.sum(1) - 1) <= TOL)))
check("(a) OR-Tools assignment: total", close(aa.optimal_cost(), ra.objective))
check("(a) OR-Tools assignment: x, every cell", close(perm, XA))
bp = np.zeros((6, 6)); bp[list(N), list(best)] = 1
check("(a) brute force over 720 permutations: total", close(sum(t[j, best[j]] for j in N), ra.objective))
check("(a) brute force over 720 permutations: x, every cell", close(bp, XA))
check("(a) exported .mps in HiGHS: total", close(ha, ra.objective))
check("(a) exported .mps in HiGHS: x, every cell", close(hxa, XA.ravel()))
fl = np.array(flow_b)
bal = [sum(fl[a] for a in A if arcs[a][0] == u) - sum(fl[a] for a in A if arcs[a][1] == u) for u in range(5)]
check("(b) flows within capacity and balanced at every node",
      bool(np.all(fl >= -TOL) and all(fl[a] <= arcs[a][2] + TOL for a in A) and close(bal, s)))
check("(b) OR-Tools min-cost flow: cost", close(fo.optimal_cost(), rb.objective))
check("(b) OR-Tools min-cost flow: flow, every arc", close(ort_flow, fl))
check("(b) NetworkX network simplex: cost", close(nx_cost, rb.objective))
check("(b) exported .mps in HiGHS: cost", close(hb, rb.objective))
check("(b) exported .mps in HiGHS: flow, every arc", close(hxb, fl))
yv = np.array(y_val)
check("(c) y is 0 or 1 on every arc", bool(np.all(np.abs(yv - yv.round()) <= TOL)))
check("(c) NetworkX Dijkstra: length", close(dij_len, rc.objective))
check("(c) NetworkX Dijkstra: path", dij == path, "same node sequence")
check("(c) all simple paths: length", close(brute[0], rc.objective))
check("(c) all simple paths: path", brute[1] == path, "same node sequence")
check("(c) OR-Tools min-cost flow with 1 unit: length", close(g.optimal_cost(), rc.objective))
check("(c) exported .mps in HiGHS: length", close(hc, rc.objective))
check("(c) exported .mps in HiGHS: y, every arc", close(hxc, yv))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
# - 전수 조사는 작업 10개 정도까지만 가능합니다. 이 카드가 보이려는 점이 그것입니다. 흐름 알고리즘은 이 규모를 훨씬 넘어서도 쓸 수 있다고 교육자료가 설명하지만, 이 예제는 큰 규모의 속도를 재지 않았습니다.
# - 흐름 문제의 LP가 정수 답을 준다는 정리는 이 예제에서 따로 시험하지 않았습니다. 결과가 정수인 것만 확인했습니다.
# - 교육자료도 지적하듯 대부분의 LP는 분수 해를 가질 수 있습니다. 정수 답이 공짜로 나오는 것은 흐름 구조(0, 1, −1 계수) 덕분이며, 로트 크기나 셋업이 붙으면 이 성질이 깨집니다(카드 3).
# - 작업 6개, 수송 지점 5개, 경로 그래프 노드 6개의 가상 예제입니다. 이동 시간의 불확실성, 설비 고장, 작업 순서는 다루지 않았습니다.
#
# discopt는 0.x 버전이고 릴리스가 잦은 패키지입니다. 그래서 버전을 고정하고, 모델을 `.mps` 파일로 내보내 다른 풀이기로 다시 풉니다(위 검증). OR-Tools의 배정과 min-cost flow는 discopt와 독립된 풀이기로 같은 답을 확인합니다.
#
# ## 교육자료
# - MIT OpenCourseWare 15.053 Optimization Methods in Management Science, Spring 2013, 강의 16 "Networks 2: Network flows" (The Minimum Cost Flow Problem), James Orlin. 2013-04-23. 슬라이드 56쪽.
# - URL: https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/resources/mit15_053s13_lec16/
# - 라이선스: CC BY-NC-SA 4.0. 5-12쪽의 일부 이미지는 라이선스에서 제외되어 있으므로 재사용하지 않습니다.
# - 해당 부분: 14-18쪽 수송 문제, 19-21쪽 일반 min-cost flow LP, 22-26쪽 예제, 29-34쪽 정수성 정리, 35-41쪽 특수한 경우(최단 경로 36쪽, 최대 흐름 37쪽, 배정 38-41쪽). 최단 경로 알고리즘 자체는 강의 15 "Networks 1: Shortest path problem" 35-61쪽에 있습니다.
# - 인용(원문 그대로):
#   - 30쪽: "If the supplies, demands, and capacities of a minimum cost flow problem are all integral, then every basic feasible solution is integer valued."
#   - 38쪽: "The assignment problem is the special case of transportation problem in which all supplies and demands are 1."
#   - 36쪽: "The optimal solution will send a flow of 1 unit along the shortest path from node 1 to node 5."
# - 도구 문서(보조): https://developers.google.com/optimization/assignment/assignment_example, https://developers.google.com/optimization/flow/mincostflow
