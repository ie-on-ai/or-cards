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
# # 카드 3. 셋업이 있는 로트 사이징 (MIP)
#
# 이 노트북은 요약(`summaries/03.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 가상 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 제품을 바꿔 생산할 때마다 셋업(changeover)에 시간과 비용이 듭니다. 큰 로트로 한 번에 만들면 셋업은 줄지만 재고를 오래 들고 있어야 합니다. 작은 로트로 자주 만들면 재고는 줄지만 셋업이 늘어납니다. 어느 주에 얼마를 만들어야 셋업 비용과 재고 비용의 합이 가장 작은지가 결정 사항입니다. 매주 만드는 단순한 규칙이 얼마나 손해인지도 이 예제로 비교합니다.

# %% [markdown]
# ## 모델
# - 결정 변수: 주 t의 생산량 x(0 이상), 주 말 재고 I(0 이상), 주 t에 셋업을 하면 1인 이진 변수 y.
# - 데이터: 8주 동안의 주간 수요는 20, 50, 10, 50, 50, 10, 20, 40개입니다(합계 250). 셋업 한 번의 비용은 100, 재고 비용은 개당 주당 1입니다.
# - 목적: 셋업 비용과 재고 비용의 합 최소화.
# - 제약: 재고 균형(전주 재고 + 생산 = 수요 + 주 말 재고), 그리고 생산은 셋업한 주에만 가능하다는 big-M 연결 x ≤ M·y입니다. 용량 변형에서는 주당 생산 한도 90개를 추가합니다.
# - 분류: 이진 변수가 있는 MIP(mixed-integer programming)입니다. 한 제품이고 용량 제한이 없는 경우는 Wagner-Whitin 문제로 알려져 있습니다.
#
# ### 입력 자료
# | 주 $t$ | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
# |---|---:|---:|---:|---:|---:|---:|---:|---:|
# | 수요 $D_t$ (개) | 20 | 50 | 10 | 50 | 50 | 10 | 20 | 40 |
#
# 셋업 한 번의 비용 $S$ = 100 (가상 단위/회), 재고 비용 $H$ = 1 (가상 단위/개·주), 용량 변형의 주당 생산 한도 $C$ = 90개(코드의 `CAP`)입니다.
#
# ### 수식
# $$
# \begin{aligned}
# \min_{x, I, y}\quad & \sum_{t} \left( S\, y_t + H\, I_t \right) && \text{(setup + holding cost)} \\
# \text{s.t.}\quad & I_{t-1} + x_t = D_t + I_t && \forall\, t \quad \text{(balance\_t)} \\
# & x_t \le M_t\, y_t && \forall\, t \quad \text{(link\_t)} \\
# & x_t \ge 0,\; I_t \ge 0 && \forall\, t \quad \text{(nonneg)} \\
# & y_t \in \{0, 1\} && \forall\, t \quad \text{(binary)}
# \end{aligned}
# $$
#
# 여기서
# - $t \in \{1, \dots, 8\}$은 주이고, $I_0 = 0$입니다.
# - $D_t$는 주 $t$의 수요(개), $S$는 셋업 비용, $H$는 개당 주당 재고 비용입니다(모두 위 표의 값).
# - $x_t$는 주 $t$의 생산량(개), $I_t$는 주 말 재고(개), $y_t$는 주 $t$에 셋업을 하면 1인 이진 변수입니다(결정 변수).
# - $M_t$는 big-M입니다. 기본 모델은 남은 수요의 합 $\sum_{u \ge t} D_u$, 용량 변형은 $C$ = 90, 아래 비교에서는 1000도 씁니다.
# - 제약 이름 `balance_t`, `link_t`는 아래 코드의 제약 이름과 같고, `nonneg`는 변수의 하한 `lb=0`, `binary`는 이진 변수 선언입니다.
#
# **API 변경(검증에서 확인):** PuLP 4.2.0에서는 `pulp.LpVariable("x", 0)`과 `lowBound=` 형식이 실패합니다. 변수는 `prob.add_variable(name, lowBound=, upBound=, cat=)`로 만듭니다. `prob.solve(...)`는 정수 대신 `LpSolveStats` 객체(`status_str`, `gap_rel`, `best_bound`, `time`)를 돌려줍니다. 온라인의 PuLP 예제 대부분이 그대로는 실행되지 않습니다.
#
# PuLP 4.2.0에는 CBC가 포함되어 있지 않았고, `listSolvers(onlyAvailable=True)`는 CPSAT, SCIP_PY, HiGHS만 보였습니다. CBC는 시험하지 않았고 다른 경로로 들어오는지도 확인하지 않았습니다. SCIP_PY는 통계에 gap과 bound를 주지 않았습니다(None).

# %% [markdown]
# 아래 셀이 이 수식을 그대로 옮긴 모델입니다. 모델링 계층은 discopt(0.12.0)이고, 풀이는 discopt의 `solve()`입니다. 최적 gap 0을 요청합니다(`gap_tolerance=0`).

# %%
import itertools
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import discopt.modeling as dm
import highspy
import pulp
import pyscipopt

# 상한 없는 변수마다 discopt가 경고를 내므로 그 메시지만 끕니다(수식은 x, I >= 0 뿐입니다). 모델은 바뀌지 않습니다.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9                  # 아래 검증의 허용오차
GAP_MAX = 1e-9              # 이보다 gap이 큰 MIP 결과는 최적해로 찍지 않습니다
LIMIT = 60.0                # 풀이기 호출 한 번에 허용하는 시간(초). 카드 규모에서는 1초 안팎입니다.
SCIP_MEMORY_MB = 4000.0     # SCIP 메모리 한도(MB). HiGHS와 discopt에는 메모리 옵션이 없어 시간 한도만 둡니다.

D = [20, 50, 10, 50, 50, 10, 20, 40]    # D_t: 주간 수요(개)
S, H = 100.0, 1.0                        # S: 셋업 한 번의 비용, H: 개당 주당 재고 비용
T = len(D)
W = range(T)
CAP = 90                                 # C: 용량 변형의 주당 생산 한도(개)


def stop(message):
    """최적해가 아닌 상태로 끝난 풀이기의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message)
    sys.exit(1)


def build(cap=None, bigM=None, relax=False):
    """셋업+재고 비용을 최소화하는 로트 사이징 모델. relax=True면 y를 0~1 연속으로 풉니다(LP 완화)."""
    m = dm.Model("lot")
    x = m.continuous("x", shape=(T,), lb=0)                                                 # x_t >= 0   (nonneg)
    I = m.continuous("I", shape=(T,), lb=0)                                                 # I_t >= 0   (nonneg)
    y = m.continuous("y", shape=(T,), lb=0, ub=1) if relax else m.binary("y", shape=(T,))   # y_t in {0,1}  (binary)
    m.minimize(dm.sum(lambda t: S * y[t] + H * I[t], over=W))                               # min sum S y_t + H I_t
    for t in W:
        prev = I[t - 1] if t else 0
        m.subject_to(prev + x[t] == D[t] + I[t], name=f"balance_{t}")                      # (balance_t)
        M = bigM or cap or sum(D[t:])                                                       # M_t
        m.subject_to(x[t] <= M * y[t], name=f"link_{t}")                                    # (link_t)
    return m, x, I, y


def solve(cap=None, bigM=None, relax=False):
    m, x, I, y = build(cap, bigM, relax)
    r = m.solve(time_limit=LIMIT, gap_tolerance=0.0)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    if not relax and r.gap is not None and r.gap > GAP_MAX:
        stop(f"discopt stopped with gap {r.gap:g}")
    vec = np.concatenate([np.asarray(r.value(v), float).ravel() for v in (x, I, y)])   # x, I, y 순서
    return m, r, vec

# %% [markdown]
# ## 풀기
# 최적 gap 0을 요청합니다(`gap_tolerance=0`).

# %%
m, r, vec = solve()
plan = [round(float(v)) for v in vec[:T]]
weeks = [t + 1 for t in W if plan[t] > 0]
print("최적 비용 =", round(r.objective, 6), " 상태 =", r.status, " gap =", r.gap)
print("생산 계획(주 1~8) =", plan, " 셋업한 주 =", weeks)
print("셋업 비용 =", S * len(weeks), " 재고 비용 =", round(r.objective, 6) - S * len(weeks))

# %% [markdown]
# ## 결과
# 최적 비용은 480입니다. 계획은 1주 80개, 4주 110개, 7주 60개이고 나머지 주는 생산하지 않습니다. 셋업은 3번(1, 4, 7주)으로 300이고, 재고 비용은 180입니다. 비용 480은 셋업 300과 재고 180의 합입니다. discopt는 최적(optimal)으로 끝났고 gap은 0.0입니다. 최적 gap 0은 요청한 값입니다(gap_tolerance=0).
#
# 매주 생산하는 단순 규칙은 셋업 8번으로 비용이 800이고 재고는 없습니다. 최적보다 66.7 % 비쌉니다.
#
# 용량 변형(주당 90개 이하)의 최적 비용은 520입니다. discopt 계획은 1주 80, 4주 50, 5주 60, 7주 60개이고 gap은 0.0입니다.
#
# big-M 선택이 LP 완화(relaxation)의 하한에 주는 영향은 큽니다. M을 1000으로 두면 LP 하한이 25.0입니다. M을 남은 수요 합으로 두면 하한이 253.992165(약 254)입니다. 진짜 최적은 480입니다. 하한이 480에 가까울수록 MIP 풀이기가 탐색할 범위가 줄어듭니다.

# %%
def plan_cost(plan_x):
    """생산 계획의 비용. 재고가 모자라는 주가 있으면 None."""
    inv, c = 0, 0
    for t in W:
        inv += plan_x[t] - D[t]
        if inv < -1e-9:
            return None
        c += S * (plan_x[t] > 0) + H * inv
    return c

naive = plan_cost(D)                       # 매주 수요만큼 생산
print("매주 생산 비용 =", naive, " 최적보다 %.1f %% 비쌉니다" % (100 * (naive - r.objective) / r.objective))

# %% [markdown]
# ## 직접 바꿔 보기
# 용량 변형은 주당 생산 한도 90개를 추가합니다. 아래 셀에서 `CAP`을 바꿔 다시 풀어 보세요. 기본값 90에서는 최적 비용이 520입니다. 한도가 너무 낮으면 수요를 채울 수 없어 풀리지 않을 수 있습니다.

# %%
CAP = 90                                    # 주당 생산 한도(개)
mc, rc, vc = solve(cap=CAP)
print(f"용량 변형(주당 {CAP}개 이하): 최적 비용 = {round(rc.objective, 6)}  계획 = {[round(float(v)) for v in vc[:T]]}  gap = {rc.gap}")

# %% [markdown]
# ## 검증
# 모든 검사는 허용오차 1e-9로 비교하고(수가 아닌 규칙은 규칙을 적습니다), 비용만이 아니라 모든 주의 생산량 x, 재고 I, 셋업 y를 비교합니다. 용량 변형은 비용이 같은 다른 최적해가 있어(아래) 계획이 풀이기마다 다를 수 있으므로, 각 계획을 모든 제약과 대조해 보고 비용을 다시 계산해 비교합니다. 출력은 검사 이름과 규칙만 보여 줍니다(잔차는 기계마다 달라 찍지 않습니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.
# - Wagner-Whitin 동적계획법(직접 짠 코드): 비용 480, 계획이 discopt와 같습니다. 일치합니다.
# - 내보낸 `.mps` 파일을 HiGHS(highspy)와 SCIP(pyscipopt)가 직접 풀어 독립 확인합니다. HiGHS에는 메모리 한도 옵션이 없어 시간 한도만 두고, SCIP에는 시간 한도와 메모리 한도를 둡니다.
# - 같은 모델을 PuLP로 따로 써서 HiGHS와 SCIP(PuLP의 SCIP_PY)로 풉니다. 비용 480, 같은 계획입니다. 일치합니다.
# - 용량 변형의 전수 조사: 셋업 패턴 2^8 = 256개를 모두 계산해 비용 520을 얻었습니다. discopt의 520과 같습니다. 계획은 다릅니다(전수 조사는 1주 80, 4주 50, 5주 80, 8주 40). 비용이 같은 다른 최적해입니다. 두 계획 모두 셋업이 4번이고 셋업 400과 재고 120의 합이 520입니다(이 합은 요약 작성 때 다시 계산했습니다).
# - LP 완화: 내보낸 완화 모델도 HiGHS로 풀어 같은 하한을 얻고, 하한이 진짜 최적 480 이하임을 확인합니다.

# %%
def pulp_mip(solver, cap=None, bigM=None, relax=False):
    """같은 모델을 PuLP로 다시 쓴 것(독립 정식화)."""
    pm = pulp.LpProblem("lot", pulp.LpMinimize)
    x = [pm.add_variable(f"x{t}", lowBound=0) for t in W]                     # PuLP 4: 변수는 문제가 만듭니다
    I = [pm.add_variable(f"I{t}", lowBound=0) for t in W]
    y = [pm.add_variable(f"y{t}", cat="Continuous" if relax else "Binary", upBound=1 if relax else None) for t in W]
    pm += pulp.lpSum(S * y[t] + H * I[t] for t in W)
    for t in W:
        prev = I[t - 1] if t else 0
        pm += prev + x[t] == D[t] + I[t]
        pm += x[t] <= (bigM or cap or sum(D[t:])) * y[t]
    st = pm.solve(solver)
    if st.status_str != "Optimal" or (st.gap_rel is not None and st.gap_rel > GAP_MAX):
        stop(f"PuLP solve ended {st.status_str} (gap {st.gap_rel}, limit {LIMIT:g} s)")
    model_status = getattr(getattr(pm, "solverModel", None), "getStatus", None)
    if callable(model_status) and model_status() != "optimal":
        stop(f"PuLP solver model ended {model_status()} (limit {LIMIT:g} s)")
    return (dict(obj=round(pulp.value(pm.objective), 6), x=[round(v.value()) for v in x], status=st.status_str, gap=st.gap_rel),
            np.array([v.value() for v in x + I + y]))


def highs_file(model):
    """내보낸 .mps 를 HiGHS가 직접 풉니다."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lot.mps"
        model.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)           # HiGHS에는 메모리 한도 옵션이 없습니다
        h.setOptionValue("mip_rel_gap", 0.0)
        h.readModel(str(path))
        h.run()
        if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
            stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
        return h.getInfo().objective_function_value, np.array(h.getSolution().col_value)


def scip_file(model):
    """내보낸 .mps 를 SCIP(pyscipopt)이 직접 풉니다."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "lot.mps"
        model.to_mps(str(path))
        s = pyscipopt.Model()
        s.hideOutput()
        s.setParam("limits/time", LIMIT)
        s.setParam("limits/memory", SCIP_MEMORY_MB)
        s.setParam("limits/gap", 0.0)
        s.readProblem(str(path))
        s.optimize()
        if s.getStatus() != "optimal":
            stop(f"SCIP on the exported file ended {s.getStatus()} (limits {LIMIT:g} s, {SCIP_MEMORY_MB:g} MB)")
        names = {v.name: s.getVal(v) for v in s.getVars()}
        return s.getObjVal(), np.array([names[f"{n}_{t}"] for n in "xIy" for t in W])


# Wagner-Whitin 동적계획법: f[j] = j주부터 끝까지 채우는 최소 비용(j주 초 재고 0)
f = [0.0] * (T + 1)
choice = [0] * T
for j in range(T - 1, -1, -1):
    best = None
    for k in range(j + 1, T + 1):           # j주에 생산해 j..k-1주 수요를 모두 채웁니다
        hold = sum(H * (u - j) * D[u] for u in range(j, k))
        v = S + hold + f[k]
        if best is None or v < best:
            best, choice[j] = v, k
    f[j] = best
ww_plan, j = [0] * T, 0
while j < T:
    ww_plan[j] = sum(D[j:choice[j]])
    j = choice[j]
print("Wagner-Whitin DP:", f[0], ww_plan)

# PuLP + HiGHS, PuLP + SCIP_PY (PuLP 4.2.0에서 선택 가능한 풀이기는 CPSAT, SCIP_PY, HiGHS였습니다)
rh, vh = pulp_mip(pulp.HiGHS(msg=False, timeLimit=LIMIT, gapRel=0))
rs, vs = pulp_mip(pulp.SCIP_PY(msg=False, timeLimit=LIMIT, gapRel=0, options=[f"limits/memory={SCIP_MEMORY_MB}"]))
print("PuLP + HiGHS:", rh["obj"], rh["x"], " gap =", rh["gap"])
print("PuLP + SCIP_PY:", rs["obj"], rs["x"])
rpc, vpc = pulp_mip(pulp.HiGHS(msg=False, timeLimit=LIMIT, gapRel=0), cap=CAP)
print("PuLP + HiGHS, capacitated:", rpc["obj"], rpc["x"])

# 용량 변형의 전수 조사: 셋업 패턴 2^8 = 256개를 모두 확인합니다.
# 패턴이 정해지면 수요를 용량 안에서 가능한 한 늦게 생산하는 것이 재고 비용이 가장 작습니다.
def brute_capacitated(cap):
    best = None
    for pat in itertools.product([0, 1], repeat=T):
        need, xx = 0, [0] * T
        for t in range(T - 1, -1, -1):
            need += D[t]
            q = min(need, cap) if pat[t] else 0
            xx[t] = q
            need -= q
        if need > 0:
            continue
        c = plan_cost(xx)
        if c is not None and (best is None or c < best[0]):
            best = (c, xx)
    return best

bf = brute_capacitated(CAP)
print("brute force 2^8 capacitated:", bf)

# LP 완화: y를 0~1 연속으로 풀어 big-M 선택에 따른 하한을 비교합니다.
relax = {}
for label, bm in (("M = 1000", 1000), ("M = 남은 수요 합", None)):
    mr, rr, _ = solve(bigM=bm, relax=True)
    relax[label] = (mr, round(rr.objective, 6))
    print("LP 완화,", label, "-> 하한 =", relax[label][1], "(진짜 최적 480)")

# 내보낸 .mps 파일을 HiGHS, SCIP가 직접 풉니다
h_obj, h_vec = highs_file(m)
s_obj, s_vec = scip_file(m)
hc_obj, hc_vec = highs_file(mc)
sc_obj, sc_vec = scip_file(mc)

failed = []


def check(name, ok, rule=None):
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule or f'tol {TOL:g}'})")
    if not ok:
        failed.append(name)


def expand(plan_x):
    """생산 계획의 x, I, y (y는 x > 0인 주에 1)."""
    inv = np.cumsum(np.array(plan_x, float) - np.array(D, float))
    return np.concatenate([np.array(plan_x, float), inv, (np.array(plan_x) > 0).astype(float)])


def feasible(v, cap=None):
    """해 (x, I, y)를 정식화의 모든 제약에 댑니다."""
    xx, II, yy = v[:T], v[T:2 * T], v[2 * T:]
    prev = np.concatenate([[0.0], II[:-1]])
    big = np.array([(cap or sum(D[t:])) for t in W], float)
    return bool(np.all(np.abs(prev + xx - np.array(D) - II) <= TOL) and np.all(xx <= big * yy + TOL)
                and np.all(xx >= -TOL) and np.all(II >= -TOL) and np.all(np.abs(yy - yy.round()) <= TOL))


close = lambda a, b: bool(np.all(np.abs(np.asarray(a, float) - np.asarray(b, float)) <= TOL * (1 + np.abs(np.asarray(b, float)))))
obj, objc = round(r.objective, 6), round(rc.objective, 6)
check("discopt uncapacitated: balance, big-M link, x, I >= 0, y binary", feasible(vec))
check("discopt uncapacitated: gap and bound close (gap 0, bound = cost)", close(r.gap, 0.0) and close(r.bound, obj))
check("Wagner-Whitin: cost", close(f[0], obj))
check("Wagner-Whitin: x, I, y, every week", close(expand(ww_plan), vec))
check("exported .mps in HiGHS: cost", close(h_obj, obj))
check("exported .mps in HiGHS: x, I, y, every week", close(h_vec, vec))
check("exported .mps in SCIP: cost", close(s_obj, obj))
check("exported .mps in SCIP: x, I, y, every week", close(s_vec, vec))
check("PuLP + HiGHS: cost", close(rh["obj"], obj))
check("PuLP + HiGHS: x, I, y, every week", close(vh, vec))
check("PuLP + SCIP_PY: cost", close(rs["obj"], obj))
check("PuLP + SCIP_PY: x, I, y, every week", close(vs, vec))
check("naive rule costs more than the optimum", naive > obj, "strictly greater")
check("discopt capacitated: balance, link with M = capacity, x <= capacity, y binary", feasible(vc, CAP) and bool(np.all(vc[:T] <= CAP + TOL)))
check("discopt capacitated: cost recomputed from the plan", close(plan_cost(vc[:T]), objc))
check("brute force 2^8: cost", close(bf[0], objc))
check("brute force 2^8: plan feasible, cost recomputed", feasible(expand(bf[1]), CAP) and close(plan_cost(bf[1]), objc))
check("exported .mps in HiGHS, capacitated: cost", close(hc_obj, objc))
check("exported .mps in HiGHS, capacitated: plan feasible, cost recomputed", feasible(hc_vec, CAP) and close(plan_cost(hc_vec[:T]), objc))
check("exported .mps in SCIP, capacitated: cost", close(sc_obj, objc))
check("exported .mps in SCIP, capacitated: plan feasible, cost recomputed", feasible(sc_vec, CAP) and close(plan_cost(sc_vec[:T]), objc))
check("PuLP + HiGHS, capacitated: cost", close(rpc["obj"], objc))
check("PuLP + HiGHS, capacitated: plan feasible, cost recomputed", feasible(vpc, CAP) and close(plan_cost(vpc[:T]), objc))
for label, (mr, val) in relax.items():
    check(f"LP relaxation ({label}): exported .mps in HiGHS", close(highs_file(mr)[0], val))
    check(f"LP relaxation ({label}): at most the true optimum", val <= obj + TOL)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
# - 8주, 한 제품의 작은 예제입니다. 카드 규모 전체 실행이 1 s 안에 끝나고 gap 0으로 풀리므로 시간 제한과 gap이 실제로 작동하는 모습은 보여 주지 못합니다. 제품과 기간이 늘면 모델이 빠르게 커집니다.
# - Wagner-Whitin 동적계획법은 한 제품, 용량 제한 없음일 때만 쓸 수 있습니다. 용량 변형의 전수 조사는 기간이 늘면 2^T로 늘어나 쓸 수 없습니다.
# - 교차 확인은 내보낸 `.mps`를 푸는 HiGHS와 SCIP, 그리고 PuLP로 다시 쓴 모델에 한정했습니다. 용량 변형은 계획이 여러 개일 수 있어 계획의 일치가 아니라 제약 적합과 비용의 일치로 확인합니다.
# - 이 예제는 셋업 비용만 다루고 셋업 시간, 제품 간 순서 의존, 여러 제품이 자원을 나눠 쓰는 경우는 다루지 않았습니다.
# - 타이트한 재정식화(확장 공식)와 big-M LP 완화가 약한 이유는 교육자료에서 확인한 것이 없어 이 카드는 숫자 비교(25.0, 약 254, 480)로만 보입니다.
# - discopt는 0.x 버전이고 릴리스가 잦은 패키지입니다. 그래서 버전을 고정하고, 모델을 `.mps` 파일로 내보내 다른 풀이기로 다시 풉니다(위 검증).

# %% [markdown]
# Mittelmann 벤치마크(plato.asu.edu/bench.html, 2026-11-14 확인. MILP 목록(MIPLIB2017)의 갱신일은 2026-10-28)는 크고 어려운 문제를 푸는 속도를 비교하며, 이 예제 크기에서는 도구 사이 차이가 없습니다. 그 비교는 MIPLIB2017의 공개 문제 240개를 12코어 데스크톱에서 문제당 2시간 제한으로 푼 결과이며, 기본 설정 기준입니다.
#
# ## 교육자료
# 이 방법에는 한 곳에서 전부 다루는 열린 자료가 없어 둘로 나눠 인용합니다.
#
# 1) 로트 사이징과 Wagner-Whitin
# - George Liberopoulos(University of Thessaly, 기계공학과), "Inventory Control Under Known Time-Varying Demand", 강의 "Production Planning and Scheduling" 슬라이드, 2016-05-19. 영어 슬라이드 29쪽.
# - URL: https://opencourses.uth.gr/modules/document/file.php/MHXB125/Deterministic%20Time%20Varying%20Demand%20Inventory%20Models.pdf (강의 페이지: https://opencourses.uth.gr/courses/MHXB125/)
# - 라이선스: 강의 페이지에 "CC - Αναφορά - Μη Εμπορική Χρήση - Όχι Παράγωγα Έργα"(CC BY-NC-ND 3.0 링크)가 표기되어 있습니다. 강의 단위 고지이고 PDF 자체에는 라이선스 줄이 없습니다. 링크만 걸고 내용을 복사하지 않습니다.
# - 해당 부분: 3-4쪽 모델과 big-M 정식화, 5쪽 10주 예제(출처로 Hopp and Spearman, Factory Physics가 슬라이드에 적혀 있음), 6-14쪽 휴리스틱, 15쪽 최적해와 Wagner-Whitin 성질, 16-21쪽 Wagner-Whitin 전진 절차. 자료의 10주 예제에서 매주 생산(lot-for-lot)은 비용 1000, Wagner-Whitin 최적은 580입니다. 이 숫자는 자료의 것이며 이 카드 예제의 숫자와 다릅니다.
# - 인용(원문 그대로):
#   - 16쪽: "Problem is a pure combinatorial problem"
#   - 17쪽: "Forward algorithm: Consider successively t -period problems, t = 1,..., T"
#   - 4쪽: "M : very BIG number"
# - 슬라이드는 "Wagner-Whitin"을 여러 곳에서 "Wagner-Whiting"으로 잘못 적습니다. 15쪽 성질 식의 마지막 항은 오타로 보이므로 인용하기 전에 확인해야 합니다. 이 슬라이드는 M을 어떻게 고르는지 다루지 않습니다.
# - 방법의 원 논문: Wagner and Whitin (1958), Management Science 5(1), 89-96. 설명 페이지 https://en.wikipedia.org/wiki/Dynamic_lot-size_model 은 접근되지만, 논문 DOI 링크는 확인하지 못했습니다.
#
# 2) big-M과 하한의 질
# - MIT OpenCourseWare 15.053, 강의 11 "Integer programming formulations", James Orlin. 17-24쪽 고정비 문제(fixed-charge), 24쪽 계수 선택. CC BY-NC-SA 4.0.
# - URL: https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/resources/mit15_053s13_lec11/
# - 인용(원문 그대로): 24쪽 "However, larger coefficients can make problems harder to solve."
# - 보조: 같은 과정의 "IP reference guide for integer programming formulations"(Orlin), 4-5쪽. https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/resources/mit15_053s13_iprefguide/
#   - 5쪽: "The disadvantage of this approach is that the running time of the integer programming algorithm may depend on the choice of M."
#   - 1쪽: "It is widely accepted that the best integer programming formulations are those that result in fast solutions by integer programming solvers."
# - MIT 15.053에는 로트 사이징 강의가 없습니다(슬라이드 전체에서 검색해 확인). 이 과정은 big-M의 원리에만 인용하고, 25.0과 약 254라는 하한 숫자는 이 예제가 직접 계산한 값입니다.
