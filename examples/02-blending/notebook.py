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
# # 카드 2. 배합과 사양 제약 (LP)
#
# 이 노트북은 요약(`summaries/02.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 교과서식 가상 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 원료 세 가지를 섞어 100 kg 한 배치를 만듭니다. 제품 사양은 유효 성분 40 % 이상, 불순물 2.5 % 이하입니다. 사양을 지키면서 원료비가 가장 낮은 배합을 찾는 것이 결정 사항입니다. 사양이 빠듯할수록 원료비는 올라갑니다. 그래서 사양을 조금 풀면 비용이 얼마나 줄어드는지도 알아야 합니다.

# %% [markdown]
# ## 모델
# - 결정 변수: 배치에 넣을 원료 A, B, C의 양(kg, 0 이상).
# - 목적: 원료비 최소화. kg당 비용은 A 2, B 5, C 4입니다(비용 단위는 예제에서 정하지 않았습니다).
# - 제약: 총량은 100 kg입니다. 유효 성분은 kg당 A 0.20, B 0.60, C 0.40이고 배치 전체에서 40 kg 이상이어야 합니다. 불순물은 kg당 A 0.05, B 0.01, C 0.04이고 배치 전체에서 2.5 kg 이하여야 합니다.
# - 분류: LP. 총량이 고정되어 있으면 가중 평균이 일차식이 되므로 배합 문제는 LP로 풉니다.
#
# ### 입력 자료
# | | 원료 A | 원료 B | 원료 C | 배치 조건 |
# |---|---:|---:|---:|---:|
# | 비용 $c_j$ (가상 단위/kg) | 2 | 5 | 4 | |
# | 유효 성분 $a_j$ (kg 성분/kg 원료) | 0.20 | 0.60 | 0.40 | 배치 전체 $\ge 40$ kg |
# | 불순물 $q_j$ (kg 불순물/kg 원료) | 0.05 | 0.01 | 0.04 | 배치 전체 $\le 2.5$ kg |
# | 총량 $T$ (kg) | | | | 100 |
#
# ### 수식
# $$
# \begin{aligned}
# \min_{x}\quad & \sum_{j} c_j\, x_j && \text{(total cost)} \\
# \text{s.t.}\quad & \sum_{j} x_j = T && \text{(total)} \\
# & \sum_{j} a_j\, x_j \ge a_{\min} && \text{(content\_spec)} \\
# & \sum_{j} q_j\, x_j \le q_{\max} && \text{(impurity\_spec)} \\
# & x_j \ge 0 && \forall\, j \quad \text{(nonneg)}
# \end{aligned}
# $$
#
# 여기서
# - $j \in \{A, B, C\}$는 원료입니다.
# - $c_j$는 원료 $j$의 kg당 비용, $a_j$는 kg당 유효 성분, $q_j$는 kg당 불순물입니다(모두 위 표의 값).
# - $T = 100$ kg은 배치 총량, $a_{\min} = 40$ kg은 유효 성분 하한, $q_{\max} = 2.5$ kg은 불순물 상한입니다.
# - $x_j$는 결정 변수로, 배치에 넣는 원료 $j$의 양(kg)입니다.
# - 제약 이름 `total`, `content_spec`, `impurity_spec`은 아래 코드의 제약 이름과 같고, `nonneg`는 변수의 하한 `lb=0`입니다. `total cost`는 목적식입니다.
#
# 아래 셀이 이 수식을 그대로 옮긴 모델입니다. 모델링 계층은 discopt(0.12.0), 풀이는 discopt가 부르는 풀이기입니다. 제품 사양은 "배치 전체에서 몇 kg"으로 적었으므로 모두 일차식입니다.

# %%
import sys
import tempfile
import warnings
from itertools import combinations
from pathlib import Path

import numpy as np
import discopt.modeling as dm
import highspy
from scipy.optimize import linprog

# 상한 없는 변수마다 discopt가 경고를 내므로 그 메시지만 끕니다(수식은 x >= 0 뿐입니다). 모델은 바뀌지 않습니다.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")

TOL = 1e-9       # 아래 검증의 허용오차
LIMIT = 60.0     # 풀이기 호출 한 번에 허용하는 시간(초). 카드 규모에서는 1초 미만입니다.

c = np.array([2.0, 5.0, 4.0])              # c_j: 원료 A, B, C의 kg당 비용
a = np.array([0.20, 0.60, 0.40])           # a_j: kg당 유효 성분
q = np.array([0.05, 0.01, 0.04])           # q_j: kg당 불순물
T, a_min, q_max = 100.0, 40.0, 2.5         # 총량, 유효 성분 하한, 불순물 상한
J = range(3)


def stop(message):
    """최적해가 아닌 상태로 끝난 풀이기의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message)
    sys.exit(1)


def build(a_min=a_min, q_max=q_max):
    m = dm.Model("blend")
    x = m.continuous("x", shape=(3,), lb=0)                                              # x_j >= 0      (nonneg)
    m.minimize(dm.sum(lambda j: c[j] * x[j], over=J))                                    # min sum_j c_j x_j
    m.subject_to(dm.sum(lambda j: x[j], over=J) == T, name="total")                      # (total)
    m.subject_to(dm.sum(lambda j: a[j] * x[j], over=J) >= a_min, name="content_spec")    # (content_spec)
    m.subject_to(dm.sum(lambda j: q[j] * x[j], over=J) <= q_max, name="impurity_spec")   # (impurity_spec)
    return m, x


def solve(a_min=a_min, q_max=q_max):
    m, x = build(a_min, q_max)
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return m, x, r

# %% [markdown]
# ## 풀기
# `m.solve()`가 최적해와 제약별 dual 값(`constraint_duals`)을 돌려줍니다. 최소화 문제의 dual은 사양 한도를 한 단위 바꿀 때의 비용 변화로 읽습니다. 불순물 한도(≤)에서는 한도를 1 kg 늘렸을 때 줄어드는 비용이고, 유효 성분 하한(≥)에서는 하한을 1 kg 올렸을 때 늘어나는 비용입니다.

# %%
m, x, r = solve()
plan = np.asarray(r.value(x))
print("kg A,B,C =", np.round(plan, 4), " cost =", round(r.objective, 4))
print("content =", round(a @ plan, 4), " impurity =", round(q @ plan, 4))

# %% [markdown]
# ## 결과
# 최적 배합은 A 37.5 kg, B 62.5 kg, C 0 kg이고, 최소 비용은 387.5입니다. 이때 유효 성분은 45 kg으로 사양 40 kg보다 여유가 있고, 불순물은 2.5 kg으로 한계에 정확히 닿습니다.
#
# shadow price는 불순물 한도에서 kg당 75이고, 유효 성분 사양에서는 0입니다. 유효 성분 제약은 여유가 있어 활성이 아니므로 값이 0입니다. 불순물 한도를 0.1 kg 늘려 다시 풀면 비용이 7.5 줄었고, 이는 75 × 0.1과 같습니다. 유효 성분 사양을 41 kg으로 올려도(여전히 비활성) 비용 변화는 0이었습니다.

# %%
price = np.array([r.constraint_duals["content_spec"], r.constraint_duals["impurity_spec"]]) + 0.0
print("shadow price of content spec  =", round(price[0], 4))
print("shadow price of impurity spec =", round(price[1], 4))

# %% [markdown]
# ## 직접 바꿔 보기
# 아래 셀은 불순물 한도를 `step` kg 늘려 다시 풀고, 비용이 얼마나 줄어드는지 봅니다. 기본값 0.1 kg에서는 7.5가 줄어 shadow price 75 × 0.1과 같게 나옵니다. 유효 성분 사양을 바꾸려면 `spec`을 41로 해 보세요(비용 변화 0). 단, shadow price는 작은 변화에서만 맞습니다(아래 한계 참고).

# %%
step, spec = 0.1, 40.0            # 불순물 한도에 더할 kg, 유효 성분 사양(kg)
r2 = solve(a_min=spec, q_max=q_max + step)[2]
saving = r.objective - r2.objective   # 양수면 비용이 줄었다는 뜻
print(f"불순물 한도 +{step:g} kg, 유효 성분 사양 {spec:g} kg: 비용이 {saving:.4f} 줄었습니다 "
      f"(kg당 {saving / step:.4f}).")

# %% [markdown]
# ## 검증
# 모든 검사는 허용오차 1e-9로 비교하고, 비용만이 아니라 세 원료의 양과 두 사양의 shadow price를 모두 비교합니다. 출력은 검사 이름과 허용오차만 보여 줍니다(잔차는 기계마다 달라 찍지 않습니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.
# - 손 계산: 불순물이 활성이고 C = 0이라고 놓으면 A + B = 100, 0.05A + 0.01B = 2.5이므로 0.04A = 1.5, A = 37.5, B = 62.5입니다. 비용은 2 × 37.5 + 5 × 62.5 = 387.5로 솔버와 같습니다.
# - 꼭짓점 전수 조사: 제약 6개 중 3개가 활성인 모든 조합을 풀어 실행 가능한 것 중 가장 싼 꼭짓점을 고르면 37.5, 62.5, 0, 비용 387.5입니다. 솔버와 같습니다.
# - shadow price: 불순물 한도를 0.1 kg 늘리면 B 2.5 kg이 A로 바뀌어 2.5 × (5 − 2) = 7.5가 줄어들므로 kg당 75입니다. 솔버의 75와 같습니다.
# - 내보낸 `.mps` 파일을 HiGHS(highspy)가 직접 풀어 독립 확인합니다. HiGHS에는 메모리 한도 옵션이 없어 시간 한도만 둡니다.
# - SciPy `linprog`: 같은 모델을 다른 방식으로 세워 풀고 양, 비용, shadow price가 같은지 봅니다.

# %%
# 꼭짓점 전수 조사: LP의 최적해는 꼭짓점에 있으므로, 제약 6개 중 3개를 골라 등호로 풉니다.
# 제약: 총량(등식), 유효 성분, 불순물, A>=0, B>=0, C>=0
rows = [([1, 1, 1], T, "eq"), ([-v for v in a], -a_min, "le"),
        (list(q), q_max, "le"), ([-1, 0, 0], 0, "le"),
        ([0, -1, 0], 0, "le"), ([0, 0, -1], 0, "le")]
best = None
for idx in combinations(range(6), 3):
    if 0 not in idx:
        continue                                   # 총량 등식은 항상 활성이어야 합니다
    A = np.array([[float(v) for v in rows[i][0]] for i in idx])
    b = [rows[i][1] for i in idx]
    if abs(np.linalg.det(A)) < 1e-12:
        continue
    v = np.linalg.solve(A, b)
    feasible = all(np.dot(rw, v) <= rhs + 1e-9 or k == "eq" for rw, rhs, k in rows) and abs(v.sum() - T) < 1e-9
    if feasible and (best is None or c @ v < best[0] - 1e-12):
        best = (c @ v, v)
print("vertex enumeration: kg =", np.round(best[1], 4), " cost =", round(best[0], 4))

# 손 계산: 불순물이 활성이고 C = 0
hand = np.append(np.linalg.solve([[1, 1], [q[0], q[1]]], [T, q_max]), 0.0)

# 한도 변경 재풀이
gain_imp = r.objective - solve(q_max=q_max + 0.1)[2].objective        # 불순물 한도 +0.1 kg 로 줄어든 비용
gain_con = solve(a_min=41.0)[2].objective - r.objective               # 유효 성분 사양 +1 kg 로 늘어난 비용
print("re-solve with impurity limit +0.1 kg (small step, stays in the same basis): cost change =", round(-gain_imp, 4))
print("re-solve with content spec +1 kg (not binding): cost change =", round(gain_con, 4))

# 내보낸 .mps 를 HiGHS가 직접 풉니다
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "blend.mps"
    m.to_mps(str(path))
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT)        # HiGHS에는 메모리 한도 옵션이 없습니다
    h.readModel(str(path))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    sol = h.getSolution()
    rd = dict(zip([h.getRowName(i)[1] for i in range(h.getNumRow())], sol.row_dual))
    # HiGHS의 행 dual은 dcost/drhs 이므로 <= 행(불순물)은 부호를 뒤집어 읽습니다.
    mps = dict(obj=h.getInfo().objective_function_value, x=np.array(sol.col_value),
               dual=np.array([rd["content_spec"], -rd["impurity_spec"]]) + 0.0)

# SciPy: linprog는 <= 행만 받으므로 유효 성분 하한은 부호를 바꿔 넣습니다
rs = linprog(c, A_ub=[-a, q], b_ub=[-a_min, q_max], A_eq=[[1, 1, 1]], b_eq=[T],
             method="highs", options={"time_limit": LIMIT})
if rs.status != 0:
    stop(f"SciPy linprog did not reach an optimum (status {rs.status}: {rs.message})")
rs_price = -rs.ineqlin.marginals + 0.0

failed = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name} (tol {TOL:g})")
    if not ok:
        failed.append(name)


close = lambda u, w: bool(np.all(np.abs(np.asarray(u) - np.asarray(w)) <= TOL * (1 + np.abs(w))))
check("plan feasible: total, content, impurity, x >= 0",
      bool(abs(plan.sum() - T) <= TOL and a @ plan >= a_min - TOL and q @ plan <= q_max + TOL and np.all(plan >= -TOL)))
check("hand solve (impurity binds, C = 0): kg, every material", close(hand, plan))
check("hand solve: cost", close(c @ hand, r.objective))
check("vertex enumeration: kg, every material", close(best[1], plan))
check("vertex enumeration: cost", close(best[0], r.objective))
check("re-solve impurity limit +0.1 kg: saving = shadow price x 0.1", close(gain_imp, price[1] * 0.1))
check("re-solve content spec +1 kg: cost change = shadow price x 1", close(gain_con, price[0] * 1.0))
check("exported .mps in HiGHS: cost", close(mps["obj"], r.objective))
check("exported .mps in HiGHS: kg, every material", close(mps["x"], plan))
check("exported .mps in HiGHS: shadow prices, both specs", close(mps["dual"], price))
check("SciPy linprog: cost", close(rs.fun, r.objective))
check("SciPy linprog: kg, every material", close(rs.x, plan))
check("SciPy linprog: shadow prices, both specs", close(rs_price, price))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
# - shadow price는 작은 변화에서만 맞습니다. 검증 중 한도를 1 kg 늘려(3.5 kg) 풀었더니 계획이 A 50, B 50으로 바뀌고 비용은 350이 되었습니다. 변화는 −37.5이며 75 × 1 = −75가 아닙니다. 유효 성분 제약이 활성으로 바뀌어 기저(basis)가 달라지기 때문입니다. 검증 기록은 이 shadow price의 유효 범위를 불순물 한도 2.5 kg에서 3.0 kg까지로 적었습니다(75 × 0.5 = 37.5). 이 범위는 증가 방향만 확인했습니다.
# - 퇴화 꼭짓점에서는 dual 값이 하나로 정해지지 않습니다. 검증 중 처음 쓴 한도 3.0 kg에서는 활성 제약의 shadow price가 0으로 나왔습니다. 예제는 이를 피해 2.5 kg을 씁니다.
# - 선형 혼합 규칙만 다룹니다. 실제 화학에서는 성분 사이의 상호작용이 있어 선형 가정이 깨질 수 있습니다. 교육자료도 제품 속성이 부피 가중 평균으로 계산된다는 것을 단순화 가정으로 밝히고, 증기압은 다른 혼합 규칙을 따른다고 적습니다.
# - 원료 3종과 사양 2개의 소규모 가상 예제입니다. 실제 원료의 품질 편차, 재고, 최소 투입량은 다루지 않았습니다.
#
# 카탈로그가 제안한 CVXPY는 이 예제에서 시험하지 않았습니다. 같은 모델은 PuLP 4.2.0 + HiGHS로도 쓸 수 있지만 이 카드에서는 실행하지 않았습니다. PuLP 4.2.0은 API가 바뀌었습니다(변수는 `prob.add_variable`로 만들고, CBC는 이 설치에 포함되지 않았습니다).
#
# discopt는 0.x 버전이고 릴리스가 잦은 패키지입니다. 그래서 버전을 고정하고, 모델을 `.mps` 파일로 내보내 다른 풀이기로 다시 풉니다(위 검증).
#
# Mittelmann 벤치마크(plato.asu.edu/bench.html, 2026-11-14 확인. LP 목록(LPopt)의 갱신일은 2026-10-22)는 크고 어려운 문제를 푸는 속도를 비교하며, 이 예제 크기에서는 도구 사이 차이가 없습니다.
#
# ## 교육자료
# - J. C. Kantor(Univ. of Notre Dame), "5.4 Gasoline Blending", CBE 30338 강의 노트북(2021년 봄). 페이지에 쪽 번호가 없어 절 제목으로 가리킵니다: 5.4.1 Gasoline Product Specifications, 5.4.2 Stream Specifications, 5.4.3 Blending Model.
# - URL: https://jckantor.github.io/cbe30338-2021/05.04-Gasoline-Blending.html (저장소: https://github.com/jckantor/cbe30338-2021)
# - 라이선스: 페이지 자체에는 라이선스 표기가 없습니다. 저장소의 LICENSE-TEXT.txt는 CC BY-NC-ND 4.0입니다. 링크와 짧은 인용만 하고 본문을 옮기지 않습니다. 날짜는 페이지에 없고 서버의 수정 시각은 2021-05-08입니다.
# - 내용: 정유 공정에서 나오는 성분 흐름(stream) 7종을 섞어 휘발유를 만드는 배합 모델입니다. 평균으로 적은 사양(옥탄가 87 이상)을 총량에 곱해 일차 제약으로 바꾸는 방법을 보입니다.
# - 인용(원문 그대로):
#   - "This simplified blending model assumes the product attributes can be computed as linear volume weighted averages of the component properties."
#   - "Multiplying through by the denominator, and consolidating terms gives"
#   - "Reid vapor pressure, however, follows a somewhat different mixing rule."
# - 이 노트북의 모델은 Pyomo와 GLPK로 작성되어 있고 이 예제는 사용하지 않습니다. 노트북 코드에는 데이터 변수 이름이 맞지 않는 곳이 있어 코드를 따라 쓰지 않습니다.
