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
# # 카드 1. 제품 믹스 (LP)와 shadow price
#
# 이 노트북은 요약(`summaries/01.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 교과서식 가상 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 라인이 처리할 수 있는 시간보다 주문이 많습니다. 제품 A, B, C가 세 설비군의 가동 시간을 나눠 써야 합니다. 어느 제품을 몇 개 만들어야 이익이 가장 큰지가 결정 사항입니다. 더 중요한 질문은 병목 설비군에 한 시간을 더 확보하면 이익이 얼마나 늘어나는가입니다. 이 값을 알면 야근이나 외주의 가치를 숫자로 따질 수 있습니다.

# %% [markdown]
# ## 모델
# - 결정 변수: 제품 A, B, C의 생산 수량(0 이상).
# - 목적: 이익 최대화. 개당 이익은 A 40, B 30, C 50입니다.
# - 제약: 설비군별 사용 시간이 가용 시간 이내여야 합니다. 설비군 1은 2A + B + 3C ≤ 100, 설비군 2는 A + 2B + 2C ≤ 80, 설비군 3은 3A + B + C ≤ 90입니다.
# - 분류: 변수, 목적, 제약이 모두 일차식인 LP(linear programming)입니다. 제품당 이익과 사용 시간이 수량에 비례한다고 가정합니다. 이 모델은 계획이며 일정(schedule)이 아닙니다.
#
# ### 입력 자료
# | | 제품 A | 제품 B | 제품 C | 가용 시간 $c_i$ (h) |
# |---|---:|---:|---:|---:|
# | 설비군 1: 제품 1개당 사용 시간 $h_{1j}$ (h/개) | 2 | 1 | 3 | 100 |
# | 설비군 2: 제품 1개당 사용 시간 $h_{2j}$ (h/개) | 1 | 2 | 2 | 80 |
# | 설비군 3: 제품 1개당 사용 시간 $h_{3j}$ (h/개) | 3 | 1 | 1 | 90 |
# | 제품 1개당 이익 $p_j$ (가상 단위/개) | 40 | 30 | 50 | |
#
# ### 수식
# $$
# \begin{aligned}
# \max_{x}\quad & \sum_{j} p_j\, x_j && \text{(total profit)} \\
# \text{s.t.}\quad & \sum_{j} h_{ij}\, x_j \le c_i && \forall\, i \quad \text{(group}_i\text{)} \\
# & x_j \ge 0 && \forall\, j \quad \text{(nonneg)}
# \end{aligned}
# $$
#
# 여기서
# - $j \in \{A, B, C\}$는 제품, $i \in \{1, 2, 3\}$은 설비군입니다.
# - $p_j$는 제품 $j$의 개당 이익(가상 단위/개), $h_{ij}$는 설비군 $i$가 제품 $j$ 한 개에 쓰는 시간(h/개), $c_i$는 설비군 $i$의 가용 시간(h)입니다. 모두 위 표의 값입니다.
# - $x_j$는 결정 변수로, 제품 $j$의 생산 수량(개)입니다.
# - 제약 이름 $\text{group}_i$는 아래 코드의 제약 이름 `group1`, `group2`, `group3`과 같고, `nonneg`는 변수의 하한 `lb=0`입니다. `total profit`은 목적식입니다.
#
# 아래 셀이 이 수식을 그대로 옮긴 모델입니다. 모델링 계층은 discopt(0.12.0), 풀이는 discopt가 부르는 풀이기입니다. 행은 설비군, 열은 제품 A, B, C입니다.

# %%
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import discopt.modeling as dm
import highspy
import pulp
from scipy.optimize import linprog

# 상한 없는 변수마다 discopt가 경고를 내므로 그 메시지만 끕니다(수식은 x >= 0 뿐입니다). 모델은 바뀌지 않습니다.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9       # 아래 검증의 허용오차
LIMIT = 60.0     # 풀이기 호출 한 번에 허용하는 시간(초). 카드 규모에서는 1초 미만입니다.

p = np.array([40.0, 30.0, 50.0])           # p_j: 제품 A, B, C의 개당 이익
h = np.array([[2, 1, 3],                   # h_ij: 설비군 1이 제품 한 개에 쓰는 시간 (A, B, C)
              [1, 2, 2],                   #       설비군 2
              [3, 1, 1]], float)           #       설비군 3
c = np.array([100.0, 80.0, 90.0])          # c_i: 설비군별 가용 시간
J, I = range(3), range(3)


def stop(message):
    """최적해가 아닌 상태로 끝난 풀이기의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message)
    sys.exit(1)


def build(c):
    m = dm.Model("mix")
    x = m.continuous("x", shape=(3,), lb=0)                                        # x_j >= 0       (nonneg)
    m.maximize(dm.sum(lambda j: p[j] * x[j], over=J))                              # max sum_j p_j x_j
    for i in I:
        m.subject_to(dm.sum(lambda j: h[i, j] * x[j], over=J) <= c[i], name=f"group{i + 1}")   # (group_i)
    return m, x


def solve(c):
    m, x = build(c)
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return m, x, r

# %% [markdown]
# ## 풀기
# `m.solve()`가 최적해와 제약별 dual 값(`constraint_duals`)을 반환합니다. 이 모델은 최대화로 선언했고 dual은 "가용 시간 한 단위당 이익 증가량"으로 바로 읽힙니다(SciPy처럼 부호를 뒤집을 필요가 없습니다).

# %%
m, x, r = solve(c)
plan = np.asarray(r.value(x))
print("plan A,B,C =", np.round(plan, 4), " profit =", round(r.objective, 4))
duals = np.array([r.constraint_duals[f"group{i + 1}"] for i in I])
print("shadow prices (profit per extra hour) =", np.round(duals, 4))

# %% [markdown]
# ## 결과
# 최적 계획은 A 20개, B 15개, C 15개이고, 최대 이익은 2000입니다. 세 설비군의 시간을 모두 다 씁니다.
#
# shadow price(제약 한 단위를 늘릴 때 목적값의 변화)는 설비군 1이 시간당 10, 설비군 2가 8, 설비군 3이 4입니다. 설비군 1에서 한 시간을 더 구하면 이익이 10 늘고, 설비군 3에서는 4 늘어납니다. 병목 순서는 설비군 1, 2, 3입니다.
#
# ## 직접 바꿔 보기
# 아래 셀은 설비군 하나의 가용 시간을 바꾸고 다시 풉니다. 기본값은 설비군 1에 한 시간을 더하는 것이고, 이익 증가분이 shadow price 10과 같게 나옵니다. `group`과 `extra`를 바꿔 보세요. 단, shadow price는 우변이 일정 범위 안에 있을 때만 유효합니다(아래 한계 참고).

# %%
group, extra = 1, 1.0             # 설비군 번호(1~3), 더할 시간
c2 = c.copy()
c2[group - 1] += extra
r2 = solve(c2)[2]
gain = r2.objective - r.objective
print(f"설비군 {group}에 {extra:g}시간을 더하면 이익 증가분 = {gain:.4f}, "
      f"시간당 {gain / extra:.4f}  (shadow price {duals[group - 1]:.4f})")
# 새 계획과 이익을 보려면 r2.value(...) 와 r2.objective 를 출력해 보세요.

# %% [markdown]
# 이 계획은 퇴화(degenerate)하지 않습니다. 세 제약이 모두 활성이고 세 제품이 모두 양수이므로 shadow price가 하나로 정해집니다.
#
# ## 한계
# - shadow price는 제약 우변이 일정 범위 안에 있을 때만 유효합니다. 예제의 +1시간 증분은 그 범위 안입니다. 이 예제는 범위의 크기를 구하지 않았습니다(discopt와 SciPy의 HiGHS 인터페이스가 범위 분석을 주지 않습니다).
# - 선형 모델이므로 수율이 비례한다고 가정하고 셋업(setup)을 다루지 않습니다.
# - 변수 3개, 제약 3개의 가상 예제입니다. 실제 규모, 데이터 잡음, 수요 상한은 보여 주지 않습니다.
# - discopt는 0.x 버전이고 릴리스가 잦은 패키지입니다. 그래서 버전을 고정하고, 모델을 `.mps` 파일로 내보내 다른 풀이기로 다시 풉니다(아래 검증).
#
# ## 교육자료
# - MIT OpenCourseWare 15.053 Optimization Methods in Management Science, Spring 2013, 강의 6 "Sensitivity analysis and shadow prices", James Orlin (MIT Sloan). 슬라이드 50쪽.
# - URL: https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/resources/mit15_053s13_lec6/
# - 라이선스: CC BY-NC-SA 4.0 (사이트 하단 표기).
# - 해당 부분: 4-8쪽 제품 믹스 LP 설정(가상 사례), 24쪽 shadow price 정의, 25-29쪽 유효 범위, 11-12쪽 솔버의 민감도 보고서.
# - 이 강의 슬라이드는 스프레드시트 솔버(Excel)의 민감도 보고서 기준입니다. 경영학 수강생 대상이며 설명은 증명이 아니라 예시 중심입니다.
#
# 도구 버전: `requirements.txt`에 고정되어 있습니다(discopt 0.12.0, SciPy 1.18.1, HiGHS 1.16.0, PuLP 4.2.0).

# %% [markdown]
# ## 검증
# 모든 검사는 허용오차 1e-9로 비교하고, 목적값만이 아니라 모든 변수와 모든 dual 값을 비교합니다. 출력은 검사 이름과 허용오차만 보여 줍니다(잔차는 기계마다 달라 찍지 않습니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.
# - 한 시간 증분: 설비군 1, 2, 3의 가용 시간을 각각 1시간 늘려 다시 풀면 이익 증가분이 shadow price 10, 8, 4와 같습니다.
# - 쌍대 LP(dual LP): 쌍대 문제를 따로 풀면 y = 10, 8, 4이고 목적값은 2000입니다. 원문제의 2000과 같습니다(강쌍대성).
# - 손 계산: 세 설비군이 모두 꽉 차므로 3×3 연립방정식을 풀면 20, 15, 15입니다.
# - 내보낸 `.mps` 파일을 HiGHS(highspy)가 직접 풀어 독립 확인합니다. 파일에 MAX가 적혀 있어 부호를 뒤집을 필요가 없습니다. HiGHS에는 메모리 한도 옵션이 없어 시간 한도만 둡니다.
# - SciPy `linprog`와 PuLP + HiGHS: 같은 모델을 각자의 방식으로 세워 풀고 계획, 이익, dual이 같은지 봅니다.
#
# **PuLP API 변경(검증에서 확인):** PuLP 4.2.0에서는 `pulp.LpVariable(...)`을 직접 만들 수 없습니다. 변수는 `prob.add_variable(name, lowBound=0)`로 만듭니다. `prob.solve()`는 정수 대신 `LpSolveStats` 객체를 반환하고, `pulp.LpStatus`는 없어졌습니다(`stats.status.name` 사용). 제약의 dual 값은 `prob.get_constraint_by_name(이름).pi`입니다. 인터넷의 PuLP 예제 대부분이 그대로는 실행되지 않습니다. 또 이 설치에서는 CBC가 쓰이지 않았고 PuLP에서 선택 가능한 풀이기는 CPSAT와 HiGHS였습니다.

# %%
# 쌍대 LP: min c.y  s.t.  h^T y >= p, y >= 0
dual = dm.Model("dual")
y = dual.continuous("y", shape=(3,), lb=0)
dual.minimize(dm.sum(lambda i: c[i] * y[i], over=I))
for j in J:
    dual.subject_to(dm.sum(lambda i: h[i, j] * y[i], over=I) >= p[j], name=f"product{'ABC'[j]}")
rd = dual.solve(time_limit=LIMIT)
if rd.status != "optimal":
    stop(f"dual LP did not reach an optimum (status {rd.status})")
y_val = np.asarray(rd.value(y))

# 한 시간 증분
gains = [solve(np.where(np.arange(3) == i, c + 1, c))[2].objective - r.objective for i in I]

# 손 계산: 세 설비군이 모두 꽉 차므로 h @ x = c 를 직접 풉니다
hand = np.linalg.solve(h, c)

# 내보낸 .mps 를 HiGHS가 직접 풉니다
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "mix.mps"
    m.to_mps(str(path))
    hs = highspy.Highs()
    hs.setOptionValue("output_flag", False)
    hs.setOptionValue("time_limit", LIMIT)       # HiGHS에는 메모리 한도 옵션이 없습니다
    hs.readModel(str(path))
    hs.run()
    if hs.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    sol = hs.getSolution()
    mps = dict(obj=hs.getInfo().objective_function_value, x=np.array(sol.col_value), dual=np.array(sol.row_dual))

# SciPy: linprog는 최소화이므로 이익에 마이너스를 붙이고 marginals 부호도 뒤집습니다
rs = linprog(-p, A_ub=h, b_ub=c, method="highs", options={"time_limit": LIMIT})
if rs.status != 0:
    stop(f"SciPy linprog did not reach an optimum (status {rs.status}: {rs.message})")

# PuLP + HiGHS
pm = pulp.LpProblem("mix", pulp.LpMaximize)
px = [pm.add_variable(n, lowBound=0) for n in "ABC"]      # PuLP 4: 변수는 문제가 만듭니다
pm += pulp.lpSum(p[j] * px[j] for j in J)
for i in I:
    pm += pulp.lpSum(h[i, j] * px[j] for j in J) <= c[i], f"group{i+1}"
status = pm.solve(pulp.HiGHS(msg=False, timeLimit=LIMIT))
if status.status.name != "Optimal":
    stop(f"PuLP + HiGHS did not reach an optimum (status {status.status.name})")
p_plan = np.array([v.value() for v in px])
p_duals = np.array([pm.get_constraint_by_name(f"group{i+1}").pi for i in I])

failed = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name} (tol {TOL:g})")
    if not ok:
        failed.append(name)


close = lambda a, b: bool(np.all(np.abs(np.asarray(a) - np.asarray(b)) <= TOL * (1 + np.abs(b))))
check("plan feasible: hours <= capacity, x >= 0", bool(np.all(h @ plan <= c + TOL) and np.all(plan >= -TOL)))
check("+1 h re-solve gain = shadow price, every group", close(gains, duals))
check("dual LP objective = primal objective", close(rd.objective, r.objective))
check("dual LP y = shadow prices, every group", close(y_val, duals))
check("hand solve of hours @ x = cap = plan, every product", close(hand, plan))
check("exported .mps in HiGHS: objective", close(mps["obj"], r.objective))
check("exported .mps in HiGHS: x, every product", close(mps["x"], plan))
check("exported .mps in HiGHS: row duals, every group", close(mps["dual"], duals))
check("SciPy linprog: objective", close(-rs.fun, r.objective))
check("SciPy linprog: x, every product", close(rs.x, plan))
check("SciPy linprog: shadow prices, every group", close(-rs.ineqlin.marginals, duals))
check("PuLP + HiGHS: objective", close(pulp.value(pm.objective), r.objective))
check("PuLP + HiGHS: x, every product", close(p_plan, plan))
check("PuLP + HiGHS: duals, every group", close(p_duals, duals))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)
