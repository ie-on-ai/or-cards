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
# # 카드 23. 공용 탱크 배합 (pooling, 이차 제약 문제)
#
# 이 노트북은 요약(`summaries/23.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 가상 값이며 실제 공정이 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# 선행 카드: 카드 2 (배합과 사양 제약 (LP))
#
# ## 문제
# "원료 세 가지를 섞어 제품 두 가지를 만듭니다. 그런데 원료 둘은 공용 탱크에 먼저 모아 섞은 뒤에 두 제품 라인으로 나눠 보냅니다. 탱크 안의 불순물 농도는 그날 무엇을 얼마나 넣었느냐에 따라 달라지고, 제품마다 불순물 한도가 있습니다. 원료를 얼마나 사고, 탱크 물량을 어느 제품에 얼마나 보내야 이익이 가장 큽니까? 계산기로 풀어 보면 시작 숫자를 바꿀 때마다 다른 답이 나옵니다. 어느 답을 믿어야 합니까?"
#
# 카드 2에서는 원료의 성분이 정해져 있어서 배합이 LP였습니다. 공용 탱크가 끼면 탱크의 성분이 그날의 배합 결과로 정해집니다. 이 편은 그때 계획이 어떻게 달라지는지 봅니다. 예제는 교재에 실린 가상 문제이며 실제 공정이 아닙니다.

# %% [markdown]
# ## 모델
# MINLPLib의 `haverly` 인스턴스(Haverly 풀링 문제)를 그대로 썼습니다. 원 문제는 황 함량으로 쓰였으나, 이 예제는 이름을 "불순물 함량"으로 바꿨습니다. 단위는 예제에서 정하지 않았습니다.
# - 원료: A는 단가 6, 불순물 3 %. B는 단가 16, 불순물 1 %. C는 단가 10, 불순물 2 %.
# - 제품: X는 가격 9, 최대 100 단위, 불순물 2.5 % 이하. Y는 가격 15, 최대 200 단위, 불순물 1.5 % 이하.
# - 흐름: A와 B는 공용 탱크로 들어가고, 탱크에서 X나 Y로 나갑니다. C는 탱크를 거치지 않고 X나 Y로 직접 갑니다.
# - 결정 변수: A와 B의 구매량, C의 X행과 Y행 물량, 탱크의 X행과 Y행 물량, 탱크 불순물 농도 q(%).
# - 목적: 이익(매출 − 원료비) 최대화. MINLPLib는 이를 최소화 문제로 적으므로 목적값은 이익의 부호를 바꾼 값입니다.
# - 핵심 식: q × (탱크에서 나가는 양) = 3 × A + 1 × B. 제품 한도 식에도 (탱크 물량) × q 항이 들어갑니다. 변수끼리 곱한 항이므로 이 문제는 LP가 아니라 비볼록 이차 제약 문제(QCP, bilinear)입니다.
# - 분류: 비볼록 NLP(MINLPLib 분류는 QCP). 변수 12개(MINLPLib 원본 기준)입니다. 이 예제의 변수는 q를 포함해 7개입니다.
#
# ### 입력 자료
# 물량과 금액의 단위는 예제에서 정하지 않았으므로 물량은 "단위", 금액은 "가상 금액"으로 적습니다.
#
# | 원료 $i$ | 단가 $c_i$ (가상 금액/단위) | 불순물 $s_i$ (%) | 가는 곳 |
# |---|---:|---:|---|
# | A | 6 | 3 | 공용 탱크 |
# | B | 16 | 1 | 공용 탱크 |
# | C | 10 | 2 | 제품 X, Y로 직접 |
#
# | 제품 $j$ | 가격 $p_j$ (가상 금액/단위) | 최대 물량 $D_j$ (단위) | 불순물 한도 $\ell_j$ (%) |
# |---|---:|---:|---:|
# | X | 9 | 100 | 2.5 |
# | Y | 15 | 200 | 1.5 |
#
# ### 수식
# 처음 일곱 줄이 SCIP가 푸는 모델입니다. 코드는 MINLPLib처럼 원료비 − 매출(= −이익)을 최소화합니다. 마지막 세 줄은 같은 모델을 다르게 다루는 계산(q를 고정한 LP, 순차 LP, McCormick LP 완화)입니다.
#
# $$
# \begin{aligned}
# \min_{x,\,y,\,z,\,q}\quad & c_A\, x_A + c_B\, x_B + c_C \textstyle\sum_{j} y_j - \sum_{j} p_j \left(y_j + z_j\right) && \text{(obj: cost minus revenue)} \\
# \text{s.t.}\quad & x_A + x_B = \textstyle\sum_{j} z_j && \text{(pool\_balance)} \\
# & s_A\, x_A + s_B\, x_B = q \textstyle\sum_{j} z_j && \text{(pool\_quality, bilinear)} \\
# & y_j + z_j \le D_j && \forall\, j \quad \text{(cap}_j\text{)} \\
# & s_C\, y_j + q\, z_j \le \ell_j \left(y_j + z_j\right) && \forall\, j \quad \text{(spec}_j\text{, bilinear)} \\
# & x_A,\ x_B \ge 0, \quad 0 \le y_j \le D_j, \quad 0 \le z_j \le D_j && \forall\, j \quad \text{(bounds)} \\
# & \underline{q} \le q \le s_A && \text{(q range)} \\
# \text{fixed } q:\quad & \text{the rows above with } q \text{ a number are linear: an LP in } (x, y, z) && \text{(LP at fixed q)} \\
# \text{update:}\quad & q^{(k+1)} = \frac{s_A\, x_A^{(k)} + s_B\, x_B^{(k)}}{\sum_{j} z_j^{(k)}}, \quad \text{stop when } \left|q^{(k+1)} - q^{(k)}\right| < 10^{-9} && \text{(sequential LP)} \\
# \text{relaxation:}\quad & q\, z_j \to w_j, \quad \max\{s_B z_j,\ s_A z_j + D_j (q - s_A)\} \le w_j \le \min\{s_A z_j,\ s_B z_j + D_j (q - s_B)\} && \forall\, j \quad \text{(McCormick)}
# \end{aligned}
# $$
#
# 여기서
# - $i \in \{A, B, C\}$는 원료, $j \in \{X, Y\}$는 제품입니다.
# - $c_i$는 원료 단가(`COST`), $s_i$는 원료 불순물 %(`S_A`, `S_B`, `S_C`), $p_j$는 제품 가격(`PRICE`), $D_j$는 제품 최대 물량(`CAP`), $\ell_j$는 제품 불순물 한도 %(`LIM`)입니다. 모두 위 표의 값입니다.
# - 결정 변수: $x_A$, $x_B$는 A와 B의 구매량이자 탱크 투입량(`A`, `B`), $y_j$는 C에서 제품 $j$로 바로 가는 물량(`cx`, `cy`), $z_j$는 탱크에서 제품 $j$로 가는 물량(`px`, `py`), $q$는 탱크 불순물 %(`q`)입니다. C의 구매량은 $y_X + y_Y$입니다.
# - 곱 항 $q \sum_j z_j$와 $q\, z_j$ 때문에 `pool_quality`, `spec_X`, `spec_Y` 세 식이 이차(bilinear)입니다. 흐름과 탱크 품질 q를 함께 변수로 두는 이 형태를 흔히 P 형식(P-formulation)이라 부릅니다. 비율 변수를 쓰는 Q 형식이나 PQ 형식은 이 예제에서 쓰지 않았습니다.
# - $\underline{q}$는 q의 하한입니다. 전역 풀이 `build_scip()`에서는 $s_B = 1$(`Q_LO`), q ≥ 2.5로 제한한 풀이 `build_scip(q_min=2.5)`에서는 2.5입니다. 상한 $s_A = 3$은 `Q_HI`입니다. A와 B를 섞은 탱크가 B보다 깨끗하거나 A보다 더러울 수 없다는 범위로, 내려받은 MINLPLib 파일에는 q의 범위가 적혀 있지 않습니다.
# - 제약 이름 `pool_balance`, `pool_quality`, `cap_X`, `cap_Y`, `spec_X`, `spec_Y`는 아래 `build_scip`의 제약 이름과 같습니다. `bounds`와 `q range`는 `addVar`의 `lb`, `ub`입니다. $y_j, z_j \le D_j$는 `cap_j`에서 이미 따라 나오는 범위이며 SCIP 모델에만 적혀 있습니다. 목적식은 보조 변수 `obj`에 등식(`obj_def`)으로 묶어 최소화하고, 출력의 이익은 그 부호를 바꾼 값입니다.
# - `lp_fixed_q(q)`는 q를 숫자로 고정한 LP(SciPy `linprog`의 HiGHS)이고, 흐름의 하한 0만 둡니다. 전수 조사는 q를 1에서 3까지 2001개 값으로 바꿔 이 LP를 풉니다. `slp(q0)`는 이 LP를 풀고 탱크 흐름으로 q를 다시 계산하는 반복입니다. 탱크 흐름이 0이면 q를 그대로 두고 멈추며, 최대 100회 반복합니다. $k$는 반복 횟수입니다.
# - McCormick LP는 곱 $q\, z_j$를 새 변수 $w_j$(`w_x`, `w_y`)로 바꾸고, q의 범위 $s_B \le q \le s_A$와 $0 \le z_j \le D_j$로 만든 네 일차 부등식으로 감쌉니다. 나머지 식은 첫 일곱 줄과 같습니다.
# - 국소 NLP `nlp_local`(SciPy SLSQP)은 첫 일곱 줄과 같은 식을 풀되, 흐름의 상한은 두지 않고 q의 범위는 1에서 3입니다.
#
# 아래 셀이 이 수식을 옮긴 모델과 계산입니다.
#
# ## 도구와 버전
# - 전역 풀이기: SCIP 10.0, PySCIPOpt 6.3.0(`requirements.txt`에 고정). 공간 분기한정(spatial branch and bound)으로 비볼록 제약의 전역 최적을 보장합니다. 작성 때의 조사로는 SCIP 최신이 10.1.0이고 검증에 쓴 PySCIPOpt 6.3.0이 포함한 SCIP는 10.0입니다.
# - 보조: SciPy 1.18.1(`linprog`의 HiGHS, `minimize`의 SLSQP), NumPy 2.5.4, Python 3.12.12.
# - 라이선스: PySCIPOpt는 MIT(패키지 메타데이터). SCIP는 v9부터 Apache-2.0(작성 때의 조사 기준, 이 예제에서 라이선스 파일을 직접 열어 보지는 않았습니다). SciPy와 NumPy의 라이선스는 확인하지 않았습니다.
# - 데이터: `model.py`가 실행할 때 https://minlplib.org/lp/haverly.lp 를 내려받아 `.cache/`에 둡니다. 사이트 라이선스는 "CC-BY 4.0"입니다(minlplib.org/doc.html 하단, 2026-11-14 확인). 내려받은 파일은 저장소에 올리지 않습니다.
# - 실행: `run.sh`가 uv로 임시 환경을 만들어 `model.py`를 실행합니다. 약 3초입니다. 설치는 시스템 전체에 하지 않습니다.

# %%
from pathlib import Path
from urllib.request import urlopen
import numpy as np
from pyscipopt import Model
from scipy.optimize import linprog, minimize

CACHE = Path.cwd() / ".cache"
URL = "https://minlplib.org/lp/haverly.lp"

# 원료: 단가와 불순물 %, 제품: 가격, 최대 물량, 불순물 한도
COST = dict(A=6.0, B=16.0, C=10.0)
S_A, S_B, S_C = 3.0, 1.0, 2.0
PRICE = dict(X=9.0, Y=15.0)
CAP = dict(X=100.0, Y=200.0)
LIM = dict(X=2.5, Y=1.5)
Q_LO, Q_HI = S_B, S_A          # A와 B를 섞은 탱크는 B보다 깨끗할 수 없고 A보다 더러울 수 없습니다
NAMES = ["A", "B", "C->X", "C->Y", "pool->X", "pool->Y"]


def show(x, q=None):
    s = "  ".join(f"{n}={round(float(v), 2) + 0.0:.2f}" for n, v in zip(NAMES, x))
    return s + (f"  q={q:.3f}" if q is not None else "")


def profit(x):
    A, B, cx, cy, px, py = x
    return PRICE["X"] * (cx + px) + PRICE["Y"] * (cy + py) - COST["A"] * A - COST["B"] * B - COST["C"] * (cx + cy)


def build_scip(q_min=Q_LO):
    """전역 풀이기 SCIP용 모델. q * (탱크 물량) 항이 있는 세 식이 변수끼리 곱한 이차 제약입니다."""
    m = Model("pooling")
    m.hideOutput()
    v = {}
    for k, hi in (("A", None), ("B", None), ("cx", CAP["X"]), ("cy", CAP["Y"]), ("px", CAP["X"]), ("py", CAP["Y"])):
        v[k] = m.addVar(k, lb=0, ub=hi)
    v["q"] = m.addVar("q", lb=q_min, ub=Q_HI)
    m.addCons(v["A"] + v["B"] == v["px"] + v["py"], name="pool_balance")                         # 탱크 물량 균형
    m.addCons(S_A * v["A"] + S_B * v["B"] == v["q"] * (v["px"] + v["py"]), name="pool_quality")  # 곱 항: 탱크 불순물
    m.addCons(v["cx"] + v["px"] <= CAP["X"], name="cap_X")
    m.addCons(v["cy"] + v["py"] <= CAP["Y"], name="cap_Y")
    m.addCons(S_C * v["cx"] + v["q"] * v["px"] <= LIM["X"] * (v["cx"] + v["px"]), name="spec_X")   # 곱 항
    m.addCons(S_C * v["cy"] + v["q"] * v["py"] <= LIM["Y"] * (v["cy"] + v["py"]), name="spec_Y")   # 곱 항
    obj = m.addVar("obj", lb=None)                      # MINLPLib처럼 원료비 - 매출(= -이익)을 최소화
    m.addCons(obj == COST["A"] * v["A"] + COST["B"] * v["B"] + COST["C"] * (v["cx"] + v["cy"])
              - PRICE["X"] * (v["cx"] + v["px"]) - PRICE["Y"] * (v["cy"] + v["py"]), name="obj_def")
    m.setObjective(obj, "minimize")
    return m, v


def unpack(m, v):
    return np.array([m.getVal(v[k]) for k in ("A", "B", "cx", "cy", "px", "py")]), m.getVal(v["q"])


def lp_fixed_q(q):
    """q를 고정하면 모든 식이 일차식이어서 LP입니다."""
    c = np.array([COST["A"], COST["B"], COST["C"] - PRICE["X"], COST["C"] - PRICE["Y"], -PRICE["X"], -PRICE["Y"]])
    A_eq = [[S_A, S_B, 0, 0, -q, -q], [1, 1, 0, 0, -1, -1]]
    A_ub = [[0, 0, S_C - LIM["X"], 0, q - LIM["X"], 0], [0, 0, 0, S_C - LIM["Y"], 0, q - LIM["Y"]],
            [0, 0, 1, 0, 1, 0], [0, 0, 0, 1, 0, 1]]
    return linprog(c, A_ub=A_ub, b_ub=[0, 0, CAP["X"], CAP["Y"]], A_eq=A_eq, b_eq=[0, 0], method="highs")


def slp(q0, iters=100):
    """순차 LP: q를 추측하고, LP를 풀고, 탱크 물량으로 q를 다시 계산하는 반복."""
    q = q0
    for _ in range(iters):
        r = lp_fixed_q(q)
        flow = r.x[4] + r.x[5]
        q_new = (S_A * r.x[0] + S_B * r.x[1]) / flow if flow > 1e-9 else q
        if abs(q_new - q) < 1e-9:
            break
        q = q_new
    return q, -r.fun, r.x


def nlp_local(z0):
    """국소 NLP(SciPy SLSQP): 시작점에서 가까운 해로 갑니다."""
    f = lambda z: -profit(z[:6])
    cons = [{"type": "eq", "fun": lambda z: S_A * z[0] + S_B * z[1] - z[6] * (z[4] + z[5])},
            {"type": "eq", "fun": lambda z: z[0] + z[1] - z[4] - z[5]},
            {"type": "ineq", "fun": lambda z: LIM["X"] * (z[2] + z[4]) - S_C * z[2] - z[6] * z[4]},
            {"type": "ineq", "fun": lambda z: LIM["Y"] * (z[3] + z[5]) - S_C * z[3] - z[6] * z[5]},
            {"type": "ineq", "fun": lambda z: CAP["X"] - z[2] - z[4]},
            {"type": "ineq", "fun": lambda z: CAP["Y"] - z[3] - z[5]}]
    bnds = [(0, None)] * 6 + [(Q_LO, Q_HI)]
    r = minimize(f, np.asarray(z0, float), constraints=cons, bounds=bnds, method="SLSQP",
                 options={"maxiter": 500, "ftol": 1e-12})
    viol = max([abs(c["fun"](r.x)) for c in cons[:2]] + [max(0.0, -c["fun"](r.x)) for c in cons[2:]])
    return r, viol

# %% [markdown]
# ## 결과
# **전역 최적(SCIP).** 이익 400, 즉 MINLPLib 목적값 −400입니다. 이는 MINLPLib가 적은 primal bound −400과 같습니다. 계획은 A 0, B 100만 구매해 탱크에 넣고(q = 1 %), 탱크 100을 Y로, C 100을 Y로 보내며, X는 만들지 않습니다. Y는 200 단위가 되고 불순물은 (100 × 1 + 100 × 2) / 200 = 1.5 %로 한도에 닿습니다. 원료비 2600, 매출 3000입니다. SCIP의 dual bound도 −400, gap은 0입니다. 내려받은 MINLPLib 파일을 직접 풀어도 −400입니다.
#
# **한 지점에서 멈추는 해.** 같은 모델에 q ≥ 2.5 조건을 붙이면 최적이 이익 100으로 바뀝니다. 계획은 A 50을 탱크에 넣고(q = 3 %), 탱크 50을 X로, C 50을 X로 보내는 것입니다. X는 100 단위, 불순물은 (3 × 50 + 2 × 50) / 100 = 2.5 %입니다. 원료비 800, 매출 900입니다. 국소 NLP(SciPy SLSQP)에서 A 50, C→X 50, 탱크→X 50, q 3으로 시작하면 이익 100에서 멈추고, 모든 제약이 1e-9 안에서 만족됩니다. 전역 최적 400의 4분의 1입니다.

# %%
m, v = build_scip()
m.optimize()
x_g, q_g = unpack(m, v)
print(f"status {m.getStatus()}: profit {-m.getObjVal():.4f} (MINLPLib objective is the profit with its sign flipped; published primal bound, same sign flip: 400)")
print("plan:", show(x_g, q_g))
print(f"SCIP dual bound, same sign flip: {-m.getDualbound():.4f}, gap {round(m.getGap(), 6)}")

# 같은 모델을 게시된 MINLPLib 파일에서 읽어 직접 옮겨 적은 모델과 비교합니다
CACHE.mkdir(exist_ok=True)
lp_file = CACHE / "haverly.lp"
if not lp_file.exists():
    lp_file.write_bytes(urlopen(URL, timeout=60).read())
mf = Model("haverly_file")
mf.hideOutput()
mf.readProblem(str(lp_file))
mf.optimize()
print(f"MINLPLib file haverly.lp, SCIP: status {mf.getStatus()}, profit {-mf.getObjVal():.4f}")

# "더러운 탱크" 영역 q >= 2.5 에서의 최선 (두 번째 골짜기)
m2, v2 = build_scip(q_min=2.5)
m2.optimize()
x2, q2 = unpack(m2, v2)
print(f"SCIP restricted to pool contaminant q >= 2.5: profit {-m2.getObjVal():.4f}")
print("plan:", show(x2, q2))

# 국소 NLP(SLSQP): 시작점에 따라 어디서 멈추는가
starts = []                                 # 아래 검증에서 다시 씁니다
for name, z0 in (("start 1: all lots 50/50, q=1.5", [50, 50, 0, 0, 50, 50, 1.5]),
                 ("start 2: A=50, C->X=50, pool->X=50, q=3", [50, 0, 50, 0, 50, 0, 3.0]),
                 ("start 3: nothing bought, q=2", [0, 0, 0, 0, 0, 0, 2.0])):
    r, viol = nlp_local(z0)
    starts.append((r, viol))
    print(f"{name}: profit {-r.fun + 0.0:.4f} (all constraints met to 1e-9: {viol < 1e-9})")

# %% [markdown]
# **여러 시작점.** SLSQP를 무작위 시작점 200개(seed 0)에서 실행하면 이익 400에 160번, 이익 100에 27번, 이익 0에 11번, 그 밖이거나 수렴하지 않은 경우가 2번입니다. 이익 0은 아무것도 사지 않는 계획입니다. 시작점이 어디냐에 따라 답이 달라집니다.
#
# **순차 LP(guess-and-update).** q를 추측하고, 그 q로 LP를 풀고, 탱크 물량으로 q를 다시 계산하는 반복입니다. q 초기값 1.0, 1.1, …, 3.0의 21개 시작점 중 이익 400에 도달한 것은 1.0 하나뿐입니다. 3.0은 이익 100, 1.5는 이익 300, 2.5는 이익 50에서 멈추고, 1.6부터 2.4까지 9개는 이익 0에서 멈춥니다. 이 중 이익 300과 50은 NLP의 국소 최적도 아닙니다. 그 지점에서 SLSQP를 시작하면 각각 이익 400과 100으로 갑니다. 반복이 멈춘 것은 추측한 q와 계산한 q가 같아졌을 뿐이라는 뜻입니다.

# %%
rng = np.random.default_rng(0)
N = 200
tally = {"400": 0, "100": 0, "0": 0, "other": 0}
met = []                                    # 제약을 만족하며 멈춘 시작점의 이익(아래 검증에서 씁니다)
for _ in range(N):
    z0 = np.r_[rng.uniform(0, 100, 6), rng.uniform(Q_LO, Q_HI)]
    r, viol = nlp_local(z0)
    p = -r.fun
    if r.success and viol <= 1e-6:
        met.append(p)
    if not r.success or viol > 1e-6:
        tally["other"] += 1
    elif abs(p - 400) < 0.05:
        tally["400"] += 1
    elif abs(p - 100) < 0.05:
        tally["100"] += 1
    elif abs(p) < 0.05:
        tally["0"] += 1
    else:
        tally["other"] += 1
print(f"{N} random starts (seed 0), SLSQP stops at: profit 400: {tally['400']}, profit 100: {tally['100']}, "
      f"profit 0: {tally['0']}, other or not converged: {tally['other']}")

# 순차 LP: q 초기값 1.0, 1.1, ..., 3.0 의 21개 시작점
stops = {round(float(q0), 1): slp(float(q0))[1] + 0.0 for q0 in np.round(np.arange(1.0, 3.0001, 0.1), 1)}
for q0 in (1.0, 1.5, 2.0, 2.5, 3.0):
    print(f"sequential LP, start q0={q0:.1f}: stops at profit {stops[q0]:.2f}")
print(f"of the {len(stops)} starts q0 = 1.0, 1.1, ..., 3.0: profit 400 reached by {sum(abs(p - 400) < 0.005 for p in stops.values())}, "
      f"stopped at profit 0 by {sum(abs(p) < 0.005 for p in stops.values())}")
for q0 in (1.5, 2.5):                       # 순차 LP가 멈춘 곳에서 NLP 풀이기를 시작해 봅니다
    q_s, pr_s, x_s = slp(q0)
    r, viol = nlp_local(np.r_[x_s, q_s])
    print(f"SLSQP started at the sequential-LP stop for q0={q0:.1f} (profit {pr_s:.2f}): moves on to profit {-r.fun + 0.0:.4f}")

# %% [markdown]
# **q별 LP(전수 조사).** q를 고정하면 모든 식이 일차이므로 LP가 됩니다. q를 1에서 3까지 2001개 값으로 훑으면 최대 이익은 q = 1.000에서 400입니다. 대표 값은 q = 1.00에서 400, 1.25에서 366.67, 1.50에서 300, 1.75, 2.00, 2.25에서 모두 0, 2.50에서 50, 2.75에서 83.33, 3.00에서 100입니다. 곡선의 봉우리는 q = 1.000(이익 400)과 q = 3.000(이익 100) 두 곳입니다.

# %%
qs = np.round(np.linspace(Q_LO, Q_HI, 2001), 6)
prof = np.array([-lp_fixed_q(q).fun for q in qs])
i = int(np.argmax(prof))
print(f"2001 values of q from {Q_LO:.0f} to {Q_HI:.0f}: best profit {prof[i]:.4f} at q = {qs[i]:.3f}")
for q in (1.0, 1.25, 1.5, 1.75, 2.0, 2.25, 2.5, 2.75, 3.0):
    print(f"  q = {q:4.2f}: best profit with the pool at that quality {-lp_fixed_q(q).fun + 0.0:7.2f}")
loc = [j for j in range(len(qs)) if (j == 0 or prof[j] >= prof[j - 1]) and (j == len(qs) - 1 or prof[j] >= prof[j + 1])
       and prof[j] > 1e-6]
peaks = []
for j in loc:
    if not peaks or qs[j] - peaks[-1][0] > 0.05:
        peaks.append((qs[j], prof[j]))
print("local peaks of the profit-versus-q curve with positive profit: " + "; ".join(f"q={a:.3f} profit {b:.2f}" for a, b in peaks))

# %% [markdown]
# ## 직접 바꿔 보기
# 아래 셀은 탱크 불순물 q를 하나로 정하고 LP를 풉니다. 기본값 q = 1.5는 위 표의 이익 300과 같게 나옵니다. `q`를 1에서 3 사이의 다른 값으로 바꿔 보세요.

# %%
q = 1.5
print(f"q = {q:g}: best profit with the pool at that quality {-lp_fixed_q(q).fun + 0.0:.2f}")

# %% [markdown]
# **LP 완화의 상한.** 곱 항 하나하나를 McCormick 포락선(변수 범위로 곱을 감싸는 일차 부등식)으로 바꾼 LP를 풀면 이익 상한이 500입니다(목적값으로는 −500). 진짜 최적 400보다 100 높습니다. 이 LP의 계획은 탱크 불순물을 2 %로 두면서 실제 흐름으로는 (3 × 50 + 1 × 100) / 150 ≈ 1.67 %가 되어 서로 맞지 않으며, 그 틈이 상한을 부풀립니다. MINLPLib에 게시된 dual bound는 BARON −400.0000004, COUENNE −400, GUROBI −400, LINDO −400, SCIP −400.0000019이고 ANTIGONE만 −600입니다.

# %%
# 변수: A, B, C->X, C->Y, pool->X, pool->Y, q, w_x (= pool->X * q), w_y (= pool->Y * q)
# 곱 항 하나하나를 McCormick 포락선(변수 범위로 곱을 감싸는 일차 부등식)으로 바꿉니다
c = np.zeros(9)
c[:6] = [COST["A"], COST["B"], COST["C"] - PRICE["X"], COST["C"] - PRICE["Y"], -PRICE["X"], -PRICE["Y"]]
def row(d):
    r = np.zeros(9)
    for k, val in d.items():
        r[k] = val
    return r
A_eq = [row({0: S_A, 1: S_B, 7: -1, 8: -1}), row({0: 1, 1: 1, 4: -1, 5: -1})]
A_ub = [row({2: S_C - LIM["X"], 4: -LIM["X"], 7: 1}), row({3: S_C - LIM["Y"], 5: -LIM["Y"], 8: 1}),
        row({2: 1, 4: 1}), row({3: 1, 5: 1})]
b_ub = [0, 0, CAP["X"], CAP["Y"]]
for p, w, U in ((4, 7, CAP["X"]), (5, 8, CAP["Y"])):
    A_ub += [row({p: Q_LO, w: -1}), row({p: Q_HI, 6: U, w: -1}), row({p: -Q_HI, w: 1}), row({p: -Q_LO, 6: -U, w: 1})]
    b_ub += [0, Q_HI * U, 0, -Q_LO * U]
bounds = [(0, None)] * 4 + [(0, CAP["X"]), (0, CAP["Y"]), (Q_LO, Q_HI), (0, None), (0, None)]
rel = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=[0, 0], bounds=bounds, method="highs")
print(f"LP relaxation bound as profit {-rel.fun:.4f} against {-m.getObjVal():.4f}, "
      f"so the bound overstates profit by {-rel.fun + m.getObjVal():.4f}")
A_, B_, flow = rel.x[0], rel.x[1], rel.x[4] + rel.x[5]
print(f"relaxed plan: A={A_:.2f}, B={B_:.2f}, pool flow {flow:.2f}; the pool is assumed at q={rel.x[6]:.3f}, "
      f"but the flows give ({S_A:g} x {A_:.0f} + {S_B:g} x {B_:.0f}) / {flow:.0f} = {(S_A * A_ + S_B * B_) / flow:.2f}")

# %% [markdown]
# 이 예제가 보이는 것: 공용 탱크가 있으면 LP가 아니고, 국소 풀이기와 반복법은 시작점에 따라 이익 100이나 0에서 멈출 수 있으며, 전역 풀이기는 400을 보장합니다. 보이지 않는 것: 큰 규모에서의 풀이 시간, 실제 공정의 혼합 법칙, 실제 원료의 품질 편차입니다.
#
# ## 검증
# - 게시된 값: MINLPLib 페이지의 primal bound −400을 SCIP가 −400.0000으로 재현했습니다. 직접 옮겨 적은 모델과 내려받은 `haverly.lp`가 같은 값을 줍니다. 내려받은 파일은 원료 조사 때 저장한 사본과 바이트 단위로 같습니다.
# - 손 계산: 전역 계획은 원료비 16 × 100 + 10 × 100 = 2600, 매출 15 × 200 = 3000, 이익 400입니다. 국소 계획은 원료비 6 × 50 + 10 × 50 = 800, 매출 9 × 100 = 900, 이익 100입니다. 둘 다 풀이기 값과 같습니다.
# - q별 LP 전수 조사(HiGHS, SCIP와 코드를 공유하지 않음): 최대 이익 400, q = 1.000. 곡선의 두 봉우리가 SCIP의 두 답(400과 q ≥ 2.5 제한에서의 100)과 맞습니다.
# - 다른 풀이기: SciPy SLSQP가 400, 100, 0 세 값으로 갈라집니다. 이는 전수 조사 곡선과 같은 그림입니다.
# - 일치하지 않는 점: MINLPLib에 게시된 ANTIGONE의 dual bound는 −600이고 이 예제의 McCormick LP 상한은 −500입니다. 둘 다 최적 −400 이하의 유효한 하한이며, 서로 다른 완화이므로 일치하지 않는 것이 정상입니다.
# - 검증 기록: `examples/23-pooling/VERIFY.md`.
#
# 노트북은 이 검사들을 `PASS 이름 (tol …)` 또는 `FAIL 이름 (tol …)` 한 줄씩으로 찍습니다. 풀이기 값끼리, 그리고 손 계산과 비교하는 허용오차는 1e-6(SCIP의 기본 실행 가능 허용오차 `numerics/feastol`과 같은 값)입니다. SLSQP의 제약 만족과 순차 LP의 고정점은 그 코드가 쓰는 기준인 1e-9로 봅니다. 출력은 검사 이름과 허용오차만 보여 주고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다. 목적값만이 아니라 일곱 결정 변수를 모두 비교합니다.
# - 실행 가능성: SCIP의 두 계획(전역, q ≥ 2.5 제한)을 모델의 모든 식과 범위에 다시 넣어 만족하는지 봅니다.
# - 게시된 값과 파일: 전역 이익이 MINLPLib primal bound(부호를 바꾸면 400)와 같고, SCIP의 dual bound가 목적값과 같습니다. 내려받은 `haverly.lp`를 푼 SCIP의 변수 열두 개가 직접 옮겨 적은 모델의 원료비, 매출, 구매량, 흐름, q와 같습니다.
# - 손 계산: 두 계획의 일곱 변수와 원료비, 매출, 이익이 위 손 계산과 같습니다.
# - q를 고정한 LP(HiGHS): SCIP 계획의 q에서 풀면 여섯 흐름과 이익이 SCIP 계획과 같습니다(두 계획 모두).
# - 전수 조사: 최대 이익과 그 q, 두 봉우리의 q와 이익이 SCIP의 두 답과 같습니다.
# - SLSQP: 세 시작점이 이익 400, 100, 0에서 멈추고 모든 제약을 1e-9 안에서 만족하며, 시작점 1은 전역 계획에, 시작점 2는 q ≥ 2.5 제한 계획에 닿습니다. 무작위 시작점 200개 중 제약을 만족하며 멈춘 어느 것도 전역 이익 400을 넘지 않습니다.
# - 순차 LP: 21개 시작점 중 탱크 흐름이 있는 멈춤 지점마다, 멈춘 q로 LP를 다시 풀면 같은 q가 다시 계산되고 같은 이익이 나옵니다(고정점).
# - McCormick LP: 이익 상한 500이 전역 이익 400 이상입니다(유효한 상한).

# %%
import sys

TOL = 1e-6          # 풀이기 값끼리, 손 계산과 비교하는 허용오차(SCIP 기본 numerics/feastol과 같은 값)
TOL_STOP = 1e-9     # 위 SLSQP 출력의 제약 만족 기준이자 순차 LP의 멈춤 기준
PUBLISHED_PROFIT = 400.0   # MINLPLib primal bound -400의 부호를 바꾼 값
failed = []


def check(name, ok, tol=TOL):
    print(f"{'PASS' if ok else 'FAIL'} {name} (tol {tol:g})")
    if not ok:
        failed.append(name)


close = lambda a, b: bool(np.all(np.abs(np.asarray(a, float) - np.asarray(b, float))
                                 <= TOL * (1 + np.abs(np.asarray(b, float)))))


def feasible(x, q, q_min):
    """모델의 모든 식(pool_balance, pool_quality, cap_j, spec_j)과 범위(bounds, q range)를 만족하는지.
    허용오차는 위 close와 같이 오른쪽 변의 크기에 비례합니다(TOL x (1 + |오른쪽 변|))."""
    A, B, cx, cy, px, py = x
    eq = [(A + B, px + py), (S_A * A + S_B * B, q * (px + py))]
    le = [(cx + px, CAP["X"]), (cy + py, CAP["Y"]),
          (S_C * cx + q * px, LIM["X"] * (cx + px)), (S_C * cy + q * py, LIM["Y"] * (cy + py)),
          *((-v, 0.0) for v in x), (cx, CAP["X"]), (px, CAP["X"]), (cy, CAP["Y"]), (py, CAP["Y"]),
          (q_min, q), (q, Q_HI)]
    return (all(abs(a - b) <= TOL * (1 + abs(b)) for a, b in eq)
            and all(a <= b + TOL * (1 + abs(b)) for a, b in le))


cost = lambda x: COST["A"] * x[0] + COST["B"] * x[1] + COST["C"] * (x[2] + x[3])
revenue = lambda x: PRICE["X"] * (x[2] + x[4]) + PRICE["Y"] * (x[3] + x[5])
profit_g, profit_2 = -m.getObjVal(), -m2.getObjVal()

# 손 계산의 두 계획 (A, B, C->X, C->Y, pool->X, pool->Y), q
hand_g, hand_qg = [0, 100, 0, 100, 0, 100], 1.0      # B 100만 탱크에, 탱크 100과 C 100을 Y로
hand_2, hand_q2 = [50, 0, 50, 0, 50, 0], 3.0         # A 50만 탱크에, 탱크 50과 C 50을 X로

# 내려받은 MINLPLib 파일의 변수(x1 = 원료비, x2 = 매출, x3..x12는 model.py 머리말의 대응)
fv = {var.name: mf.getVal(var) for var in mf.getVars()}
A, B, cx, cy, px, py = x_g
file_expected = dict(x1=cost(x_g), x2=revenue(x_g), x3=A, x4=B, x5=cx + cy, x6=cx + px, x7=cy + py,
                     x8=cx, x9=cy, x10=px, x11=py, x12=q_g)

check("SCIP global: status optimal, dual bound = objective (gap 0)",
      m.getStatus() == "optimal" and close(m.getDualbound(), m.getObjVal()))
check("SCIP global: profit = MINLPLib published primal bound, sign flipped", close(profit_g, PUBLISHED_PROFIT))
check("SCIP global plan meets every row and bound of the model", feasible(x_g, q_g, Q_LO))
check("MINLPLib file haverly.lp in SCIP: status optimal, objective = transcription",
      mf.getStatus() == "optimal" and close(mf.getObjVal(), m.getObjVal()))
check("MINLPLib file haverly.lp in SCIP: every variable = transcription (cost, revenue, lots, flows, q)",
      sorted(fv) == sorted(file_expected) and close([fv[k] for k in file_expected], list(file_expected.values())))
check("hand calculation, global plan: every flow and q", close(x_g, hand_g) and close(q_g, hand_qg))
check("hand calculation, global plan: cost 2600, revenue 3000, profit 400",
      close([cost(x_g), revenue(x_g), profit_g], [2600, 3000, 400]))
check("SCIP restricted to q >= 2.5: status optimal, plan meets every row and bound",
      m2.getStatus() == "optimal" and feasible(x2, q2, 2.5))
check("hand calculation, restricted plan: every flow and q", close(x2, hand_2) and close(q2, hand_q2))
check("hand calculation, restricted plan: cost 800, revenue 900, profit 100",
      close([cost(x2), revenue(x2), profit_2], [800, 900, 100]))
for label, x_s, q_s in (("global", x_g, q_g), ("restricted", x2, q2)):
    lp = lp_fixed_q(q_s)
    check(f"LP at fixed q (HiGHS), q of the SCIP {label} plan: every flow and the profit",
          lp.status == 0 and close(lp.x, x_s) and close(-lp.fun, profit(x_s)))
check("grid of 2001 q values: best profit and its q = SCIP global", close([prof[i], qs[i]], [profit_g, q_g]))
check("grid: the two positive peaks = SCIP global and SCIP restricted to q >= 2.5, q and profit",
      len(peaks) == 2 and close([*peaks[0], *peaks[1]], [q_g, profit_g, q2, profit_2]))
check("SLSQP starts 1, 2, 3: profit 400, 100, 0", close([-r.fun for r, _ in starts], [400, 100, 0]))
check("SLSQP starts 1, 2, 3: every constraint met", all(viol < TOL_STOP for _, viol in starts), TOL_STOP)
check("SLSQP start 1 = SCIP global plan, start 2 = SCIP restricted plan, every variable",
      close(starts[0][0].x, np.r_[x_g, q_g]) and close(starts[1][0].x, np.r_[x2, q2]))
check(f"SLSQP, {N} random starts: no stop that meets every constraint is above the SCIP global profit",
      all(p <= profit_g + TOL * (1 + abs(profit_g)) for p in met))
fixed_points = []
for q0 in stops:
    q_s, pr_s, x_s = slp(q0)
    if x_s[4] + x_s[5] > 1e-9:                          # 탱크 흐름이 있는 멈춤 지점만
        lp = lp_fixed_q(q_s)
        flow = lp.x[4] + lp.x[5]
        fixed_points.append(flow > 1e-9 and abs((S_A * lp.x[0] + S_B * lp.x[1]) / flow - q_s) < TOL_STOP
                            and abs(-lp.fun - pr_s) < TOL_STOP)
check(f"sequential LP, {len(stops)} starts: every stop with pool flow is a fixed point (same q, same profit)",
      len(fixed_points) > 0 and all(fixed_points), TOL_STOP)
check("McCormick LP relaxation: profit bound >= SCIP global profit (a valid bound)",
      -rel.fun >= profit_g - TOL * (1 + abs(profit_g)))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
# - 게시된 값(MINLPLib)은 SCIP 등 여러 풀이기의 결과이고, 이 예제가 재현한 것은 SCIP와 SciPy 결과입니다. 이 예제가 더한 것은 q별 전수 조사, 순차 LP, 국소 NLP 다중 시작, McCormick 상한 계산입니다.
# - 변수 12개의 아주 작은 문제입니다. 모양을 보이는 것이며 규모에 따른 풀이 시간이나 대형 풀링 문제는 시험하지 않았습니다. 대형 인스턴스가 MINLPLib에 있다는 것만 확인했고 열어 보지 않았습니다.
# - 순차 LP는 추측과 갱신만 하는 단순한 반복으로, 직접 구성한 것입니다. Haverly가 1978년에 제안한 recursion 방법 자체를 읽거나 재현한 것은 아닙니다. 두 원 논문(Haverly 1978, Adhya 외 1999)은 열어 보지 않아서 이 요약의 어떤 숫자도 거기서 가져오지 않았습니다.
# - SLSQP가 이익 100에서 멈추는 것은 국소 해가 있다는 증거이지, 그 지점이 모든 방향에서 엄밀한 국소 최적이라는 증명은 아닙니다. 전수 조사의 q 간격은 0.001입니다. 이보다 좁은 봉우리는 놓칠 수 있지만, 곡선이 구간별로 매끄럽고 SCIP의 전역 결과가 전 구간을 덮습니다.
# - 이익 0 결과는 아무것도 사지 않는 계획이며 q가 의미 없는 퇴화 지점입니다.
# - McCormick LP는 직접 만든 완화이며 q의 범위를 1에서 3으로 정했습니다(A와 B 사이). SCIP 내부 완화와 같지 않습니다.
# - 두 번째 전역 풀이기는 시험하지 않았습니다. pip만으로 설치되는 전역 풀이기를 따로 찾아보지 않았습니다.
# - "공용 탱크", "원료", "제품"은 설명을 위한 이름이며 실제 공정을 주장하지 않습니다. 탱크 안에서 성분이 평균으로 섞인다고 가정했고, 체류 시간, 탱크 재고 변화, 전환 손실, 원료 품질 편차는 다루지 않았습니다.
# - 회사 데이터나 설비로 시험한 결과가 아닙니다.
#
# ## 교육자료
# - 자료: MINLPLib, 인스턴스 `haverly`. https://minlplib.org/haverly.html (2026-11-14 열어 읽음). 라이브러리 설명 페이지 https://minlplib.org/doc.html 하단에 "Last updated: 2026-09-14"와 "License: CC-BY 4.0"이 적혀 있습니다. 라이선스는 사이트와 라이브러리에 대한 표기로 읽었고, 원래 GAMS 모델의 라이선스는 확인하지 않았습니다.
# - 가르치는 부분: 풀링 문제의 모양, 즉 중간 탱크가 있으면 품질 균형이 흐름과 농도의 곱이 되어 LP를 벗어난다는 점입니다. 페이지의 항목으로 이를 확인했습니다.
# - 페이지에 적힌 항목(그대로): "Application: Pooling problem", "Problem type: QCP", "#Variables: 12", "#Nonlinear Variables: 3", "Primal Bounds: -400.", "Added to library: 31 Jul 2001", "Source: GAMS Model Library model haverly".
# - 페이지가 적은 참고문헌: "Haverly, C A, Studies of the Behavior of Recursion for the Pooling Problem, ACM SIGMAP Bull, 25, 1978, 19-28." 그리고 "Adhya, N, Tawarmalani, M, and Sahinidis, N V, A Lagrangian Approach to the Pooling Problem, Industrial & Engineering Chemistry Research, 38:5, 1999, 1956-1972." 두 문헌 모두 열어 읽지 않았으며, 이 카드의 숫자는 어느 쪽에서도 가져오지 않았습니다.
# - 이 자료에는 설명 문장이 없고 모델과 게시된 해만 있습니다. 풀이 방법의 설명은 SCIP와 PySCIPOpt의 공식 문서를 따라야 하나 이 예제에서 그 문서를 읽고 인용하지는 않았습니다.
