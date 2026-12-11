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
# # 카드 22. shadow price가 유효한 범위 (범핑 라인, HiGHS ranging)
#
# 이 노트북은 요약(`summaries/22.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다(함수는 `model.py`의 것을 그대로 옮겼습니다).
# 숫자는 공통 합성 키트(`kits/bumping-line/`)의 가정 값이며 실제 라인의 값이 아닙니다.
#
# 선행 카드: 카드 1 (제품 믹스 (LP)와 shadow price)
#
# ## 문제
#
# "범프 도금 설비는 하루 종일 차 있고, 노광기(stepper)도 빈 시간이 거의 없습니다. 고객이 하루에 보내는 웨이퍼는 CUP 12 lot, SNB 8 lot, RDL2 7 lot인데, 라인은 이를 다 처리하지 못합니다. 생산 계획 LP는 범프 도금 시간이 하루 1시간 늘면 하루 이익이 73.01 늘고, 노광기 시간이 1시간 늘면 24.37 늘어난다고 답합니다. 도금 PM을 줄여 하루 두세 시간을 더 확보해도 그 값이 그대로입니까? 노광기 시간을 늘리면 어디까지 이익이 늘고, 그 뒤에는 어느 설비가 막습니까? 같은 제품을 패널 라인에서 처리하면 병목과 그 값은 어떻게 달라집니까?"
#
# 카드 1은 shadow price 하나를 구했습니다. 이 편은 그 값이 유효한 범위, 범위를 넘을 때 병목이 어느 설비군으로 옮겨 가는지, 웨이퍼 라인과 패널 라인에서 그 답이 어떻게 다른지를 같은 LP로 보입니다. 무대는 OR 트랙의 공통 합성 키트 `kits/bumping-line/`이고, 모든 숫자는 가정한 값입니다. lot당 이익과 주문량은 키트에 없어 이 예제가 정한 가정 값이며, 설비 데이터나 실측값이 아닙니다.

# %% [markdown]
# ## 모델
#
# **데이터 1건.** 결정 변수는 제품별 하루 처리 lot 수(lot은 웨이퍼 25장)입니다. 키트의 가정 값으로 만든 계획 모델이며 실제 라인의 데이터가 아닙니다.
#
# **무대(키트에서 읽는 값, 모두 가정).** 예제는 키트를 읽은 뒤 키트 검사(`check_kit.validate`)를 먼저 실행하며, 이번 실행에서 문제는 0건입니다.
# - 제품: CUP(Cu pillar 위에 Ni와 SnAg cap을 올린 bump), SNB(Ni barrier 위의 SnAg solder bump), RDL2(2층 Cu RDL을 올린 WLCSP). CUP와 SNB의 경로는 10단계이고, RDL2는 38단계이며 노광기(EXP)와 현상기(DEV)를 6번, sputter, PR coat, descum, PR strip, 식각, PI coat, PI cure를 3번 지나는 re-entrant 경로입니다.
# - 제약: 키트의 설비군 13개마다 하루 사용 시간이 하루 가용 시간 이내여야 합니다. 제품별 하루 처리량은 0 이상, 주문량 이하입니다.
# - lot당 사용 시간: 경로의 방문을 모두 더합니다. 배치 설비(PR strip은 한 번에 2 lot, PI cure 오븐은 4 lot)는 키트의 규칙대로 배치가 늘 가득 찬다고 보고 공정 시간을 배치 크기로 나눕니다. 노광기는 방문마다 레티클 교체 15분이 방문의 절반에서 생긴다고 보아 7.5분을 더합니다. 웨이퍼 수나 kWh로 세는 PM(범프 도금의 양극·필터와 도금액, RDL 도금의 양극·필터, sputter 타깃)은 lot당 몫을 더합니다.
# - 하루 가용 시간: 대수 × 24시간 × MTBF / (MTBF + MTTR)에서 시간 주기 PM을 뺀 값입니다.
# - 설비군별 하루 가용 시간과 lot당 사용 시간은 아래 입력 자료 표에 있습니다.
# - 키트와의 대조: 키트의 투입 속도 하루 18 lot과 제품 비중 0.5, 0.3, 0.2를 넣으면 13개 행이 키트 검사 스크립트의 가동률(`check_kit.utilisation`)과 모두 같습니다(최대 차이 0.0). 범프 도금 PLB의 가동률은 86.4 %입니다.
# - 키트에 없는 가정: lot당 이익은 CUP 110, SNB 100, RDL2 200(단위 없는 가정 값)입니다. 하루 주문은 CUP 12, SNB 8, RDL2 7 lot입니다. 주문은 고객이 보내는 웨이퍼의 상한이며, 범핑 라인은 고객의 웨이퍼를 처리하므로 미리 만들어 둘 수 없다고 봅니다.
# - 분류: 변수, 목적, 제약이 모두 일차식인 LP(linear programming)입니다. 계획 모델이며 일정(schedule)이 아닙니다. re-entrant 방문은 계수가 커지는 것으로만 들어가고, 대기열과 큐타임(q-time)은 모델에 없습니다.
# - 분석 대상(ranging, 범위 분석): 최적해에서 값 하나만 바뀔 때 shadow price와 최적 기저(basis)가 유지되는 범위입니다. shadow price는 설비군의 하루 가용 시간이 1시간 늘 때 하루 이익이 느는 양입니다. 우변 범위는 그 shadow price가 유지되는 하루 가용 시간의 구간, 목적계수 범위는 계획이 바뀌지 않는 lot당 이익의 구간, 주문 상한 범위는 주문 1 lot의 가치가 유지되는 주문량의 구간입니다.
#
# ### 입력 자료
# 설비군 13개의 하루 가용 시간 $c_i$와 lot당 사용 시간 $h_{ij}$(경로의 방문을 모두 더한 값)입니다. 열 순서는 CUP, SNB, RDL2입니다.
#
# | 설비군 $i$ | 대수 | 하루 가용 시간 $c_i$ (h/일) | CUP $h_{i1}$ (h/lot) | SNB $h_{i2}$ (h/lot) | RDL2 $h_{i3}$ (h/lot) | lot당 방문 횟수 (회) |
# |---|---:|---:|---:|---:|---:|---|
# | SPT (sputter) | 2 | 45.00 | 1.277 | 1.277 | 3.330 | 1 / 1 / 3 |
# | CTR (PR coat) | 2 | 46.26 | 1.000 | 1.000 | 3.000 | 1 / 1 / 3 |
# | EXP (노광기) | 2 | 46.03 | 0.958 | 0.958 | 5.250 | 1 / 1 / 6 |
# | DEV (현상기) | 2 | 47.12 | 0.667 | 0.667 | 3.750 | 1 / 1 / 6 |
# | DSC (descum) | 1 | 22.43 | 0.500 | 0.500 | 1.500 | 1 / 1 / 3 |
# | PLB (범프 도금) | 1 | 22.64 | 1.187 | 0.987 | 0.987 | 1 / 1 / 1 |
# | PLR (RDL 도금) | 1 | 22.64 | 0.000 | 0.000 | 1.747 | 0 / 0 / 2 |
# | STR (PR strip) | 1 | 23.03 | 0.375 | 0.375 | 1.125 | 1 / 1 / 3 |
# | ETC (UBM과 seed 식각) | 1 | 23.03 | 0.583 | 0.583 | 1.583 | 1 / 1 / 3 |
# | PIC (PI coat) | 1 | 23.13 | 0.000 | 0.000 | 2.750 | 0 / 0 / 3 |
# | CUR (PI cure 오븐) | 1 | 23.26 | 0.000 | 0.000 | 3.750 | 0 / 0 / 3 |
# | RFL (reflow) | 1 | 23.54 | 0.500 | 0.500 | 0.500 | 1 / 1 / 1 |
# | INS (검사) | 1 | 23.69 | 0.750 | 0.750 | 0.750 | 1 / 1 / 1 |
#
# | | CUP | SNB | RDL2 |
# |---|---:|---:|---:|
# | lot당 이익 $p_j$ (가정 단위/lot) | 110 | 100 | 200 |
# | 하루 주문 상한 $u_j$ (lot/일) | 12 | 8 | 7 |
#
# ### 수식
# $$
# \begin{aligned}
# \max_{x}\quad & \sum_{j} p_j\, x_j && \text{(total profit)} \\
# \text{s.t.}\quad & \sum_{j} h_{ij}\, x_j \le c_i && \forall\, i \quad \text{(hours\_i)} \\
# & 0 \le x_j \le u_j && \forall\, j \quad \text{(orders)}
# \end{aligned}
# $$
#
# 여기서 $j \in \{\text{CUP}, \text{SNB}, \text{RDL2}\}$는 제품, $i$는 설비군 13개입니다. $p_j$는 lot당 이익(가정 단위/lot), $h_{ij}$는 설비군 $i$가 제품 $j$ 한 lot에 쓰는 시간(h/lot), $c_i$는 설비군 $i$의 하루 가용 시간(h/일), $u_j$는 하루 주문 상한(lot/일)이고 모두 위 표의 값입니다. $x_j$는 결정 변수로 제품 $j$의 하루 처리량(lot/일)입니다. 제약 이름 `hours_i`는 아래 코드의 `hours_SPT`, `hours_CTR` 등과 같고, `orders`는 변수의 상한 `ub`입니다. 패널 라인 변형은 같은 식에서 $h_{ij}$와 $x_j$의 단위(웨이퍼 환산 lot)만 바꿉니다.
#
# 분석하는 값은 최적 기저(basis)에서 나옵니다. 기저 변수의 값 $u_B(t)$는 설비군 $i$의 하루 가용 시간을 $t$만큼 바꿀 때 직선으로 움직이고, shadow price가 유지되는 범위는 모든 기저 변수가 0 이상이고 상한 이하인 $t$의 구간입니다.
#
# $$
# \begin{aligned}
# u_B(t) &= u_B^{0} + t\, d_i, \qquad d_i = B^{-1} e_i && \text{(basic values move linearly)} \\
# [t_{\min},\, t_{\max}] &= \{\, t \;:\; 0 \le u_B^{0} + t\, d_i \le \bar u_B \,\} && \text{(range of the shadow price)} \\
# y_i &= \text{HiGHS row dual of } \text{hours\_i} && \text{(profit per extra hour a day)}
# \end{aligned}
# $$
#
# 여기서 $B$는 최적 기저 행렬(0과 주문 상한 사이의 제품과 binding이 아닌 행의 여유 변수), $u_B^{0}$는 현재 기저 변수의 값, $e_i$는 $i$번째 단위 벡터, $\bar u_B$는 기저 변수의 상한(제품은 주문 상한, 여유 변수는 상한 없음)입니다. 검증의 기저 계산이 이 식을 NumPy로 직접 풉니다.
#
# **패널 라인 변형(같은 LP에서 계수만 바꿈).** 키트에는 패널 공정이 없으므로 아래 규칙은 이 예제가 정했습니다. 출처가 있는 규칙과 가정을 나눠 적습니다.
# - 단위: 웨이퍼 환산 lot(패키지 수 ÷ (1473 × 25))입니다. 웨이퍼 환산 lot당 이익과 주문은 웨이퍼 라인과 같다고 가정합니다. 곧 패키지당 이익이 같다고 보고, 설비 시간의 구조만 비교합니다.
# - 기판당 패키지 수의 비: 5929 / 1473 = 4.025입니다(Lujan 2024 표 I, 6x6 mm 패키지, 300 mm 웨이퍼 대 515x510 mm 패널). 이 비를 세 제품 모두에 적용한 것은 가정입니다.
# - 출처가 있는 규칙: 노광은 패키지당 시간이 같습니다(Palesko and Lujan 2016, III.E). sputter와 도금은 패널 한 장의 시간이 웨이퍼 한 장과 같습니다(2016, III.E). 식각과 도금의 처리 속도는 같습니다(Lujan 2024, II).
# - 가정: 검사는 면적을 훑으므로 패키지당 시간이 같습니다. PR coat, 현상, descum, PR strip, PI coat, PI cure, reflow는 패널 한 장의 시간이 웨이퍼 한 장과 같습니다. 레티클 교체는 lot 방문당 같고, 웨이퍼 수나 kWh로 센 PM은 패키지당 같습니다. 설비 대수, MTBF와 MTTR, 시간 주기 PM도 같습니다.
# - 그 결과 웨이퍼 환산 lot당 사용 시간(CUP, SNB, RDL2 순)은 SPT 0.337, 0.337, 0.887; CTR 0.248, 0.248, 0.745; EXP 0.864, 0.864, 4.686; DEV 0.166, 0.166, 0.932; DSC 0.124, 0.124, 0.373; PLB 0.36, 0.31, 0.31; PLR 0.0, 0.0, 0.494; STR 0.093, 0.093, 0.279; ETC 0.145, 0.145, 0.393; PIC 0.0, 0.0, 0.683; CUR 0.0, 0.0, 0.932; RFL 0.124, 0.124, 0.124; INS 0.75, 0.75, 0.75시간입니다. 하루 가용 시간은 웨이퍼 라인과 같습니다.
# - 민감도(가정): 패널의 노광이 패키지당 10 % 짧은 경우를 한 번 더 풉니다.
#
# ## 도구와 버전
#
# - 모델은 discopt 0.12.0(모델링 계층)으로 세웁니다. 모델을 `.mps` 파일로 내보내고, highspy 1.16.0(HiGHS 1.16.0)이 그 파일을 읽어 풀고 `Highs.getRanging()`으로 우변 범위, 목적계수 범위, 주문 상한(변수 상한) 범위를 구했습니다. discopt의 `solve()`도 같은 계획과 shadow price를 냅니다(검증). discopt는 0.x 버전이고 릴리스가 잦은 패키지입니다. 그래서 버전을 고정하고, 내보낸 파일과 HiGHS 직접 모델로 다시 확인합니다. 검증에는 SciPy 1.18.1의 `linprog`(method "highs")와 NumPy 2.5.4를 사용했습니다. Python 3.12.12입니다. 이 판들을 `requirements.txt`에 고정해 실행했습니다(PyPI 공개일: numpy 2026-10-10, scipy 2026-08-21, highspy 2026-11-11). 2026-12-11에 PyPI의 최신 판은 numpy 2.5.5, scipy 1.18.1, highspy 1.16.1이었습니다.
# - 라이선스(PyPI 메타데이터): highspy MIT(실행할 때 배너에도 표시됨), numpy BSD-3-Clause 등, scipy BSD.
# - 설치: `requirements.txt`에 세 패키지를 고정했고, `bash run.sh`가 uv로 임시 환경을 만들어 `model.py`를 실행합니다. 실행 시간은 0.31초입니다(두 번, uv 환경이 캐시된 상태). 키트 검사 `check_kit.py`는 표준 라이브러리만 사용합니다. 데이터를 내려받지 않습니다.
# - 사용상 주의(이 실행에서 확인): 내보낸 파일에 최대화(MAX)가 적혀 있어 HiGHS가 shadow price, 이익 범위, 양 끝의 이익을 이익의 방향으로 바로 반환합니다. 이전 판처럼 이익의 부호를 바꿔 최소화하면 목적계수 범위의 상한과 하한을 바꿔 읽어야 하며, 그 직접 모델은 검증에서 비교용으로 남겼습니다. 목적계수 범위의 배열은 열 3개와 행 13개를 합친 16칸이며, 앞의 3칸만 읽었습니다(그렇게 읽은 범위가 다시 풀어 본 결과와 일치합니다). HiGHS는 묶이지 않은 행에도 범위를 반환하지만 이 예제는 그 값을 출력하지 않습니다. SciPy의 `linprog`에는 이 범위 분석이 없습니다.

# %%
# 같은 폴더 model.py의 정의를 그대로 옮긴 것입니다: 키트 읽기, 키트에서 LP 계수 만들기, HiGHS 풀이와 ranging, 검증용 함수.
import os
import sys
import tempfile
import warnings
from fractions import Fraction
from pathlib import Path

import discopt
import discopt.modeling as dm
import highspy
import numpy as np
import scipy
from scipy.optimize import linprog

# 상한 없는 기본 범위에 대한 discopt의 경고 한 가지만 끕니다. 모델은 바뀌지 않습니다.
warnings.filterwarnings("ignore", message="Variables with very large or infinite declared bounds")


def kit_folder():
    """공통 키트 폴더. 커널의 작업 폴더가 노트북 폴더가 아닐 수 있어(검사 스크립트는 임시 폴더에서 실행합니다)
    작업 폴더와 PWD에서 위로 올라가며 kits/bumping-line/line.json을 찾습니다."""
    for start in (Path.cwd(), Path(os.environ.get("PWD", "."))):
        for base in (start, *start.parents):
            for cand in (base / "kits/bumping-line", base / "or-track/kits/bumping-line"):
                if (cand / "line.json").is_file() and (cand / "check_kit.py").is_file():
                    return cand.resolve()
    raise FileNotFoundError("공통 키트(kits/bumping-line)를 찾지 못했습니다. 예제 폴더나 저장소 루트에서 실행하세요.")


KIT_DIR = kit_folder()                                    # 예제 폴더에서는 ../../kits/bumping-line
sys.dont_write_bytecode = True
sys.path.insert(0, str(KIT_DIR))
import check_kit  # noqa: E402  (키트의 검사 스크립트)

INF = highspy.kHighsInf
BIG = 1e29            # HiGHS는 끝이 없는 범위를 +-1e30 이상으로 돌려줍니다
STEP = 0.01           # 범위 끝에서 안쪽, 바깥쪽을 볼 때의 간격(시간, lot, 이익)
TOL = 1e-7
LIMIT = 60.0          # 풀이기 호출 한 번에 허용하는 시간(초). 카드 규모에서는 호출을 모두 합쳐 1초 안팎입니다.
CHECK_TOL = 1e-6      # 독립 검증의 허용오차(이전 판의 assert와 같음)
KIT_TOL = 1e-12       # 키트 자체의 가동률과 비교하는 허용오차
VS_TOL = 1e-9         # discopt 경로와 HiGHS 직접 모델을 비교하는 상대 허용오차
# HiGHS에는 메모리 한도 옵션이 없어 모든 HiGHS 호출에 시간 한도만 둡니다.
CHECKS = []           # 모든 검사의 (이름, 결과, 규칙). 맨 아래 검증에서 출력합니다.


def stop(message):
    """최적해가 아닌 상태로 끝난 풀이기의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message)
    sys.exit(1)


def record(name, ok, rule=None):
    CHECKS.append((name, bool(ok), rule or f"tol {CHECK_TOL:g}"))

# 키트에 없는 가정: lot당 이익(단위 없음)과 고객이 하루에 보내는 lot 수(주문 상한)
PROFIT = {"CUP": 110.0, "SNB": 100.0, "RDL2": 200.0}
ORDERS = {"CUP": 12.0, "SNB": 8.0, "RDL2": 7.0}
# 패널 변형: Lujan 2024 표 I(6x6 mm 패키지)의 기판당 패키지 수. 노광과 검사는 패키지당 같은 시간, 나머지는 패널 한 장당 같은 시간
PKG_WAFER, PKG_PANEL = 1473, 5929
PER_PACKAGE = ("EXP", "INS")


def clean(v, nd=2):
    """출력용 반올림: -0.0은 0.0으로, 끝없는 범위는 'inf'로."""
    if abs(v) >= BIG:
        return "inf" if v > 0 else "-inf"
    return round(float(v), nd) + 0.0


def lp_data(kit, ratio=1.0, per_package=PER_PACKAGE, expose=1.0):
    """lot당 사용 시간(행: 설비군, 열: 제품)과 설비군별 하루 가용 시간. 경로의 방문을 모두 더합니다.
    ratio = 300 mm 웨이퍼 대비 기판당 패키지 수(웨이퍼 라인은 1), expose = 패널의 패키지당 노광 시간 배수."""
    groups = [g["id"] for g in kit["tool_groups"]]
    grp = {g["id"]: g for g in kit["tool_groups"]}
    lot = kit["line"]["lot_size_wafers"]
    A = np.zeros((len(groups), len(kit["products"])))
    visits = np.zeros_like(A)
    for j, p in enumerate(kit["products"]):
        for op in kit["routes"][p["route"]]:
            g = kit["operations"][op]["tool_group"]
            i, gg = groups.index(g), grp[g]
            proc = check_kit.mean_time(kit, op) / gg["batch_max_lots"]       # 배치는 늘 가득 찬다고 봅니다(키트 규칙)
            setup = gg["setup"]["share_of_visits"] * gg["setup"]["time_min"] if gg["setup"] else 0.0
            counted_pm = 0.0                                                  # 웨이퍼 수나 kWh로 세는 PM의 lot당 몫
            for item in gg["pm"]:
                if "every_wafers" in item:
                    counted_pm += lot / item["every_wafers"] * item["duration_min"]
                elif "every_kWh" in item:
                    counted_pm += lot * item["use_kWh_per_wafer"] / item["every_kWh"] * item["duration_min"]
            scale = (expose if g == "EXP" else 1.0) if g in per_package else 1.0 / ratio
            A[i, j] += proc * scale + setup / ratio + counted_pm
            visits[i, j] += 1
    cap, hours_pm = np.zeros(len(groups)), np.zeros(len(groups))
    for i, g in enumerate(groups):
        gg = grp[g]
        hours_pm[i] = sum(gg["tools"] * 24 / it["every_h"] * it["duration_min"] for it in gg["pm"] if "every_h" in it)
        cap[i] = gg["tools"] * 1440 * check_kit.availability(gg) - hours_pm[i]
    return groups, A / 60.0, cap / 60.0, visits, hours_pm / 60.0


def build(profit, H, cap, ub):
    """수식을 그대로 옮긴 discopt 모델: max p.x  s.t.  H x <= c, 0 <= x <= u."""
    n, m_ = len(profit), len(cap)
    m = dm.Model("plan")
    x = m.continuous("x", shape=(n,), lb=0, ub=np.asarray(ub, float))                      # (orders)
    m.maximize(dm.sum(lambda j: float(profit[j]) * x[j], over=range(n)))                    # (total profit)
    for i in range(m_):
        m.subject_to(dm.sum(lambda j: float(H[i, j]) * x[j], over=range(n)) <= float(cap[i]), name=f"hours_{G[i]}")   # (hours_i)
    return m, x


def highs_on_file(m):
    """내보낸 .mps 를 HiGHS가 읽어 풉니다. 파일에 MAX가 적혀 있어 dual과 ranging이 이익의 방향으로 나옵니다."""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "plan.mps"
        m.to_mps(str(path))
        h = highspy.Highs()
        h.setOptionValue("output_flag", False)
        h.setOptionValue("time_limit", LIMIT)
        h.readModel(str(path))
        h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS on the exported file did not reach an optimum (limit {LIMIT:g} s)")
    return h


def solve_highs(profit, H, cap, ub, with_discopt=False):
    """discopt 모델 -> .mps -> HiGHS: (ranging용 Highs 객체, 이익, 계획, shadow price).
    with_discopt=True면 discopt 자체의 solve() 결과도 다섯 번째 값으로 돌려줍니다."""
    m, x = build(profit, H, cap, ub)
    h = highs_on_file(m)
    sol = h.getSolution()
    out = (h, h.getInfo().objective_function_value, np.array(sol.col_value), np.array(sol.row_dual))
    if not with_discopt:
        return out
    r = m.solve(time_limit=LIMIT)
    if r.status != "optimal":
        stop(f"discopt did not reach an optimum (status {r.status}, limit {LIMIT:g} s)")
    return out + ((r, x),)


def solve_direct(profit, H, cap, ub):
    """이전 판의 HiGHS 직접 모델(-이익을 최소화). 비교용 독립 정식화로 남겼습니다."""
    n, m_ = len(profit), len(cap)
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT)
    for j in range(n):
        h.addVar(0.0, float(ub[j]))
    h.changeColsCost(n, np.arange(n, dtype=np.int32), -np.asarray(profit, dtype=float))
    for i in range(m_):
        h.addRow(-INF, float(cap[i]), n, np.arange(n, dtype=np.int32), np.asarray(H[i], dtype=float))
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"direct HiGHS build did not reach an optimum (limit {LIMIT:g} s)")
    sol = h.getSolution()
    return h, -h.getInfo().objective_function_value, np.array(sol.col_value), -np.array(sol.row_dual)


def ranging_direct(h, n, m_):
    """직접 모델은 -이익을 최소화하므로 비용 범위 [dn, up]은 이익 범위로는 [-up, -dn]입니다."""
    _, rg = h.getRanging()
    rhs = (np.array(rg.row_bound_dn.value_)[:m_], np.array(rg.row_bound_up.value_)[:m_],
           -np.array(rg.row_bound_dn.objective_)[:m_], -np.array(rg.row_bound_up.objective_)[:m_])
    cost = (-np.array(rg.col_cost_up.value_)[:n], -np.array(rg.col_cost_dn.value_)[:n])
    bound = (np.array(rg.col_bound_dn.value_)[:n], np.array(rg.col_bound_up.value_)[:n])
    return rhs, cost, bound


def solve_scipy(profit, H, cap, ub):
    r = linprog(-np.asarray(profit, float), A_ub=H, b_ub=cap, bounds=[(0, u) for u in ub], method="highs",
                options={"time_limit": LIMIT})
    if r.status != 0:
        stop(f"SciPy linprog did not reach an optimum (status {r.status}: {r.message})")
    return -r.fun, r.x, -r.ineqlin.marginals


def ranging(h, n, m_):
    """우변 범위(양 끝의 이익 포함), 목적계수 범위(이익 방향), 변수 상한 범위. 내보낸 MAX 파일에서는 HiGHS가
    이익 방향으로 바로 돌려줍니다. 열 배열은 앞의 n칸, 행 배열은 앞의 m칸입니다."""
    _, rg = h.getRanging()
    rhs = (np.array(rg.row_bound_dn.value_)[:m_], np.array(rg.row_bound_up.value_)[:m_],
           np.array(rg.row_bound_dn.objective_)[:m_], np.array(rg.row_bound_up.objective_)[:m_])
    cost = (np.array(rg.col_cost_dn.value_)[:n], np.array(rg.col_cost_up.value_)[:n])
    bound = (np.array(rg.col_bound_dn.value_)[:n], np.array(rg.col_bound_up.value_)[:n])
    return rhs, cost, bound


def dual_lp(profit, H, cap, ub):
    """쌍대 LP: min cap.y + ub.w  s.t.  H^T y + w >= 이익, y, w >= 0."""
    m, n = H.shape
    c = np.concatenate([cap, ub])
    A = -np.hstack([H.T, np.eye(n)])
    r = linprog(c, A_ub=A, b_ub=-np.asarray(profit, float), method="highs", options={"time_limit": LIMIT})
    if r.status != 0:
        stop(f"SciPy dual LP did not reach an optimum (status {r.status}: {r.message})")
    return r.x[:m], r.x[m:], r.fun


def basis_ranges(H, cap, ub, x, rows):
    """binding 행의 우변 범위를 기저 계산으로 구합니다(솔버의 ranging을 쓰지 않음).
    기저 = 0과 주문 상한 사이의 제품 + binding이 아닌 행의 여유. 범위 끝은 기저 값 하나가 0이나 상한에 닿는 점입니다."""
    m, n = H.shape
    basic = [j for j in range(n) if TOL < x[j] < ub[j] - TOL]
    slack_rows = [i for i in range(m) if i not in rows]
    assert len(basic) == len(rows), "degenerate or not square: basis algebra does not apply"
    at_ceiling = [j for j in range(n) if x[j] >= ub[j] - TOL]
    M = np.zeros((m, m))
    M[:, :len(basic)] = H[:, basic]
    for k, i in enumerate(slack_rows):
        M[i, len(basic) + k] = 1.0
    u0 = np.linalg.solve(M, cap - H[:, at_ceiling] @ ub[at_ceiling])
    upper = np.array([ub[j] for j in basic] + [np.inf] * len(slack_rows))
    labels = [("product", j) for j in basic] + [("slack", i) for i in slack_rows]
    out = {}
    for i in rows:
        d = np.linalg.solve(M, np.eye(m)[i])
        t_hi, t_lo, why_hi, why_lo = np.inf, -np.inf, None, None
        for k in range(m):
            if d[k] > 1e-12:
                hi, lo = (upper[k] - u0[k]) / d[k], -u0[k] / d[k]
                if hi < t_hi: t_hi, why_hi = hi, (labels[k], "ceiling")
                if lo > t_lo: t_lo, why_lo = lo, (labels[k], "zero")
            elif d[k] < -1e-12:
                hi, lo = -u0[k] / d[k], (upper[k] - u0[k]) / d[k]
                if hi < t_hi: t_hi, why_hi = hi, (labels[k], "zero")
                if lo > t_lo: t_lo, why_lo = lo, (labels[k], "ceiling")
        out[i] = (cap[i] + t_lo, cap[i] + t_hi, why_lo, why_hi)
    return out, basic


def slopes(f, point, step=STEP):
    """point의 왼쪽과 오른쪽에서 f의 기울기(네 번 계산)."""
    left = (f(point - step) - f(point - 2 * step)) / step
    right = (f(point + 2 * step) - f(point + step)) / step
    return left, right


def binding_rows(y):
    return [i for i in range(len(y)) if y[i] > 1e-9]


# 첫 Highs 객체가 HiGHS 배너를 출력하므로 먼저 만들고 출력을 비웁니다(검사 스크립트는 배너 줄을 걸러 냅니다)
HIGHS_VERSION = highspy.Highs().version()
sys.stdout.flush()
print(f"HiGHS {HIGHS_VERSION} (highspy), SciPy {scipy.__version__}, NumPy {np.__version__}, discopt {discopt.__version__}")
# 키트를 읽고 먼저 검사합니다
kit = check_kit.load(KIT_DIR / "line.json")
problems = check_kit.validate(kit)
if problems:
    raise SystemExit("kit check failed: " + "; ".join(problems))
print(f"kit {kit['kit']} v{kit['version']}: check_kit.validate found 0 problems")
products = [p["id"] for p in kit["products"]]
profit = np.array([PROFIT[p] for p in products])
orders = np.array([ORDERS[p] for p in products])

# 설비군별 하루 가용 시간과 lot당 사용 시간(re-entrant 방문을 모두 더함)
G, H, cap, visits, hours_pm = lp_data(kit)
grp = {g["id"]: g for g in kit["tool_groups"]}
print("group  tools  hours/day   CUP    SNB    RDL2   visits per lot CUP/SNB/RDL2")
for i, g in enumerate(G):
    print(f"  {g:4s}  {grp[g]['tools']}     {cap[i]:6.2f}    {H[i, 0]:.3f}  {H[i, 1]:.3f}  {H[i, 2]:.3f}"
          f"    {int(visits[i, 0])}/{int(visits[i, 1])}/{int(visits[i, 2])}")

# 키트와의 대조: 키트의 투입 속도와 비중을 넣으면 키트 자체의 가동률과 같은가?
share = np.array([p["share"] for p in kit["products"]])
rate = kit["line"]["start_rate_lots_per_day"]
u_kit = check_kit.utilisation(kit)
u_lp = [((H[i] @ (rate * share)) + hours_pm[i]) / (grp[g]["tools"] * 24 * check_kit.availability(grp[g]))
        for i, g in enumerate(G)]
diff = max(abs(u_lp[i] - u_kit[g][0]) for i, g in enumerate(G))
record("coefficient table = kit's own utilisation, all 13 groups", diff < KIT_TOL, f"tol {KIT_TOL:g}")
print(f"check: at the kit's {rate} lots/day and mix {'/'.join(f'{s:g}' for s in share)}, the rows give the kit's "
      f"utilisation for all {len(G)} groups (largest difference {clean(diff, 9)}); "
      f"bump plating PLB {100 * u_lp[G.index('PLB')]:.1f} %")
print("assumed: profit per lot " + ", ".join(f"{p} {PROFIT[p]:g}" for p in products)
      + "; orders (lots/day) " + ", ".join(f"{p} {ORDERS[p]:g}" for p in products))

# %% [markdown]
# ## 결과
#
# **웨이퍼 라인의 계획.** 최적 계획은 하루 CUP 7.49 lot, SNB 8 lot, RDL2 5.94 lot(합계 21.43 lot)이고 하루 이익은 2811.87입니다. 주문 27 lot 가운데 SNB만 주문을 다 처리합니다. 계획에서의 설비군 가동률은 SPT 87.9 %, CTR 72.0 %, EXP 100.0 %, DEV 69.2 %, DSC 74.3 %, PLB 100.0 %, PLR 45.8 %, STR 54.2 %, ETC 80.1 %, PIC 70.6 %, CUR 95.8 %, RFL 45.5 %, INS 67.8 %입니다. 가용 시간을 모두 사용하는 설비군(binding)은 범프 도금 PLB와 노광기 EXP 둘입니다.
#
# **shadow price와 그 범위.**
# - 범프 도금 PLB: shadow price는 하루 1시간당 73.01입니다. 하루 가용 시간이 21.19시간에서 27.18시간 사이일 때 유지됩니다. 현재 22.64시간에서 1.45시간 줄거나 4.54시간 늘 수 있습니다. 범위 양 끝의 하루 이익은 2705.96과 3143.38입니다.
# - 노광기 EXP: shadow price는 하루 1시간당 24.37입니다. 21.87시간에서 47.2시간 사이일 때 유지됩니다. 현재 46.03시간에서 24.16시간 줄 수 있지만 늘 수 있는 것은 1.17시간뿐입니다. 범위 양 끝의 하루 이익은 2223.01과 2840.42입니다.
# - re-entrant 방문의 몫: RDL2는 노광기를 6번 지나므로 lot당 노광기 시간이 5.25시간이고, CUP는 0.958시간입니다. 두 shadow price로 RDL2 한 lot이 사용하는 시간의 가치를 매기면 범프 도금 72.04와 노광기 127.96, 합계 200으로 lot당 이익 200과 같습니다. 노광기의 값은 대부분 RDL2의 반복 방문에서 나옵니다.
#
# **계획이 바뀌지 않는 이익 범위와 주문의 가치.** CUP의 lot당 이익 110은 36.51에서 115.74 사이, RDL2의 200은 91.46에서 326.9 사이이면 계획이 같습니다. SNB는 주문 상한까지 처리하며, 이익 100이 95.4 이상이면 계획이 같습니다. SNB 주문이 하루 1 lot 늘면 이익이 4.6 늘고, 이 값은 SNB 주문이 2.37 lot에서 17.35 lot 사이일 때 유지됩니다.

# %%
def report(name, H, cap):
    """풀고, 계획, binding 설비군, shadow price와 범위를 출력합니다."""
    h, z, x, y, (rd, xd) = solve_highs(profit, H, cap, orders, with_discopt=True)
    (rlo, rhi, zlo, zhi), (clo, chi), (blo, bhi) = ranging(h, len(products), len(G))
    rows = binding_rows(y)
    used = H @ x
    print(f"plan " + ", ".join(f"{products[j]} {clean(x[j])}" for j in range(3))
          + f" lots/day (total {clean(x.sum())}); profit {clean(z)} per day")
    print("utilisation at the plan: " + ", ".join(f"{g} {100 * used[i] / cap[i]:.1f} %" for i, g in enumerate(G)))
    print("binding groups: " + ", ".join(G[i] for i in rows))
    for i in rows:
        print(f"  {G[i]}: shadow price {clean(y[i])} per extra hour a day; holds for {clean(rlo[i])} .. {clean(rhi[i])}"
              f" h/day (now {clean(cap[i])}: may fall {clean(cap[i] - rlo[i])}, may rise {clean(rhi[i] - cap[i])});"
              f" profit at the ends {clean(zlo[i])} and {clean(zhi[i])}")
    rc = profit - H.T @ y                      # 제품별로 설비 시간 값을 치르고 남는 이익(주문 1 lot의 가치)
    for j in range(3):
        state = "at its order ceiling" if x[j] >= orders[j] - TOL else ("not made" if x[j] <= TOL else "in between")
        line = f"  {products[j]}: {state}; profit {profit[j]:g}, plan unchanged for {clean(clo[j])} .. {clean(chi[j])}"
        if x[j] >= orders[j] - TOL:
            line += (f"; one more lot of orders a day is worth {clean(rc[j])}, for a ceiling of"
                     f" {clean(blo[j])} .. {clean(bhi[j])} lots/day")
        print(line)
    return dict(name=name, rd=rd, xd=xd, z=z, x=x, y=y, rows=rows, rlo=rlo, rhi=rhi, zlo=zlo, zhi=zhi, clo=clo, chi=chi, blo=blo, bhi=bhi, rc=rc, H=H, cap=cap)


# 웨이퍼 라인: 계획과 범위
W = report("wafer", H, cap)
iP, iE, iC = G.index("PLB"), G.index("EXP"), G.index("CUR")
j2 = products.index("RDL2")
# re-entrant 방문의 몫: RDL2 한 lot이 범프 도금과 노광기에서 사용하는 시간의 가치
print(f"re-entry: RDL2 visits EXP {int(visits[iE, j2])} times, {clean(H[iE, j2], 3)} h per lot against "
      f"{clean(H[iE, 0], 3)} for CUP; at the prices, RDL2 pays PLB {clean(H[iP, j2] * W['y'][iP])}"
      f" + EXP {clean(H[iE, j2] * W['y'][iE])} = {clean(H[iP, j2] * W['y'][iP] + H[iE, j2] * W['y'][iE])} of its {profit[j2]:g}")

# %% [markdown]
# **범위를 넘으면(다시 풀기).**
# - 노광기를 범위 상한 47.2시간 위로 늘리면 47.2시간, 47.7시간, 49.2시간 모두 하루 이익이 2840.42로 더 늘지 않습니다. 계획은 CUP 7.27, SNB 8, RDL2 6.2 lot입니다. PI cure 오븐 CUR이 RDL2를 하루 6.2 lot에서 막기 때문입니다. 노광기의 shadow price는 0이 되고, binding 설비군은 범프 도금(92.7)과 PI cure 오븐(28.94)으로 바뀝니다. 노광기 시간을 늘린 효과는 1.17시간에서 끝납니다.
# - 범프 도금을 범위 상한 27.18시간 위로 늘리면 27.18시간, 27.68시간, 29.18시간 모두 하루 이익이 3143.38입니다. CUP가 주문 12 lot에 닿고(SNB 8, RDL2 5.12), 범프 도금의 shadow price는 0이 되며, 노광기 하나만 binding으로 남아 그 값이 38.1로 오릅니다.
# - 범프 도금을 범위 하한 21.19시간 아래로 줄이면(PM이 길어지는 경우) PI cure 오븐이 binding이 되고, 범프 도금의 shadow price는 92.7로, PI cure 오븐은 28.94로 바뀝니다. 21.19시간에서 이익 2705.96(CUP 6.05, SNB 8, RDL2 6.2), 20.69시간에서 2659.61(CUP 5.63)입니다. 범위 밖에서는 범프 도금 1시간이 73.01이 아니라 92.7의 가치를 갖습니다.

# %%
def beyond(H, cap, i, hours_list):
    """설비군 i의 하루 가용 시간을 바꿔 다시 풀고 계획, binding 설비군, shadow price를 출력합니다."""
    print(f"  {G[i]} h/day  profit    CUP    SNB   RDL2   shadow prices of the binding groups")
    for hrs in hours_list:
        c = cap.copy(); c[i] = hrs
        _, zz, xx, yy = solve_highs(profit, H, c, orders)
        b = binding_rows(yy)
        prices = ", ".join(f"{G[k]} {clean(yy[k])}" for k in b) or "none (all orders met)"
        print(f"  {clean(hrs):8}  {clean(zz):8} {clean(xx[0]):6} {clean(xx[1]):6} {clean(xx[2]):6}   {prices}")


print("stepper EXP raised past its upper end:")
beyond(H, cap, iE, [cap[iE], W["rhi"][iE], W["rhi"][iE] + 0.5, W["rhi"][iE] + 2])
print("bump plating PLB raised past its upper end:")
beyond(H, cap, iP, [cap[iP], W["rhi"][iP], W["rhi"][iP] + 0.5, W["rhi"][iP] + 2])
print("bump plating PLB lowered past its lower end:")
beyond(H, cap, iP, [W["rlo"][iP], W["rlo"][iP] - 0.5])

# %% [markdown]
# ## 직접 바꿔 보기
#
# 아래 셀은 웨이퍼 라인에서 설비군 하나의 하루 가용 시간을 바꿔 다시 풀고, 패널 라인의 패키지당 노광 시간 배수를 바꿔 다시 풉니다. 기본값은 노광기 EXP 47.7시간과 배수 1.0이며, 위 설명의 47.7시간 결과와 아래 패널 라인 변형의 계획과 같게 나옵니다. `group`, `hours_new`, `expose_panel`을 바꿔 보세요. 범위(노광기 21.87에서 47.2시간, 범프 도금 21.19에서 27.18시간) 안과 밖에서 binding 설비군과 shadow price가 어떻게 달라지는지 볼 수 있습니다.

# %%
group, hours_new = "EXP", 47.7       # 설비군 ID(SPT, CTR, EXP, DEV, DSC, PLB, PLR, STR, ETC, PIC, CUR, RFL, INS)와 새 하루 가용 시간
expose_panel = 1.0                   # 패널의 패키지당 노광 시간 배수(1.0 = 2016 논문의 규칙, 0.9 = 요약의 민감도)

c = cap.copy(); c[G.index(group)] = hours_new
_, zz, xx, yy = solve_highs(profit, H, c, orders)
print(f"wafer line, {group} at {hours_new:g} h/day: profit {clean(zz)}, plan "
      + ", ".join(f"{products[j]} {clean(xx[j])}" for j in range(3)) + "; binding: "
      + (", ".join(f"{G[k]} {clean(yy[k])}" for k in binding_rows(yy)) or "none (all orders met)"))
_, Hx, capx, _, _ = lp_data(kit, PKG_PANEL / PKG_WAFER, expose=expose_panel)
_, zz, xx, yy = solve_highs(profit, Hx, capx, orders)
print(f"panel line, exposure x {expose_panel:g} per package: profit {clean(zz)}, plan "
      + ", ".join(f"{products[j]} {clean(xx[j])}" for j in range(3)) + "; binding: "
      + (", ".join(f"{G[k]} {clean(yy[k])}" for k in binding_rows(yy)) or "none (all orders met)"))

# %% [markdown]
# **패널 라인 변형.** 같은 설비 대수와 같은 주문에서 계획은 CUP 12, SNB 8, RDL2 6.13 웨이퍼 환산 lot(합계 26.13)이고 하루 이익은 3346.66입니다. 가동률은 SPT 27.1 %, CTR 20.6 %, EXP 100.0 %, DEV 19.2 %, DSC 21.3 %, PLB 38.4 %, PLR 13.4 %, STR 15.5 %, ETC 23.1 %, PIC 18.1 %, CUR 24.6 %, RFL 13.8 %, INS 82.7 %입니다.
# - binding 설비군은 노광기 하나이며 shadow price는 하루 1시간당 42.68입니다. 17.29시간에서 50.09시간 사이일 때 유지되고, 현재 46.03시간에서 28.74시간 줄거나 4.06시간 늘 수 있습니다. 양 끝의 이익은 2120.0과 3520.0입니다.
# - 범프 도금은 binding이 아니며(shadow price 0) 하루 22.64시간 중 8.7시간을 사용합니다.
# - CUP와 SNB는 주문을 다 처리합니다. 주문이 1 lot 늘 때의 가치는 CUP 73.11(주문 7.3 lot에서 18.69 lot 사이), SNB 63.11(3.3 lot에서 14.69 lot 사이)입니다. 계획이 바뀌지 않는 이익 범위는 CUP와 SNB가 36.89 이상, RDL2가 0.0에서 542.16 사이입니다.
# - 노광기를 상한 50.09시간 위로 늘리면 50.09시간과 50.59시간 모두 RDL2가 주문 7.0 lot에 닿아 모든 주문을 처리하고, 이익은 3520.0에서 멈추며 binding 설비군이 없습니다.
# - 민감도: 노광이 패키지당 10 % 짧으면 노광기는 하루 46.03시간 중 45.28시간만 사용하고, 모든 주문을 처리해(CUP 12, SNB 8, RDL2 7.0) 이익은 3520.0이며 binding 설비군이 없습니다.
#
# **웨이퍼 라인과 패널 라인의 비교가 보여 주는 것.** 이 LP의 규칙에서는 패키지당 노광 시간이 줄지 않는 반면 sputter, 도금, 식각의 패키지당 공정 시간은 4.025분의 1로 줄어듭니다. 그래서 병목이 범프 도금과 노광기 둘에서 노광기 하나로 옮겨 가고, 노광기 1시간의 가치는 24.37에서 42.68로 오르며, 범프 도금의 가치는 73.01에서 0이 됩니다. 처리량은 같은 설비에서 하루 21.43에서 26.13 웨이퍼 환산 lot이 됩니다. 패널 라인의 노광기 범위는 현재보다 4.06시간 위에서 끝나므로, 노광 시간의 가정이 10 % 바뀌면 binding 설비군이 사라집니다. 비교 결과는 노광 시간의 가정에 민감합니다.
#
# **보여 주지 않는 것.** 패키지당 비용, 패널 설비의 투자비와 가격, dry film 재료비, 수율, warpage와 die shift, 그리고 패널 라인이 이익을 더 낸다는 결론은 이 LP 밖입니다. 이익 3346.66과 2811.87의 차이는 패키지당 이익이 같다는 가정에서 나온 숫자이며 비용 비교가 아닙니다. 키트의 제품은 고객의 device 웨이퍼 위의 bump와 fan-in RDL이므로 실제로는 패널로 옮길 수 없습니다. 패널 변형은 같은 경로를 fan-out 패널 라인에 놓았을 때 설비 시간의 구조가 병목과 shadow price를 어떻게 바꾸는지만 보입니다. 키트가 합성 값이므로 어느 설비군이 실제 병목인지도 말해 주지 않습니다.
#
# **출처가 주장한 것, 재현한 것, 더한 것.**
# - 출처의 주장: 강의(MIT OCW 15.053)는 shadow price가 우변 범위 안에서만 유효하고 민감도 보고서가 범위 밖의 일을 알려 주지 않는다고 설명합니다. CAPS 슬라이드는 설비 능력 제약 아래 이익 최대 제품 믹스를 찾고 병목 설비를 늘리는 절차를 적었습니다. SavanSys의 두 논문은 activity based cost model로 웨이퍼 대 패널의 비용을 비교했으며, 노광은 패널에서 더 오래 걸리고 sputter, 도금, 식각의 처리 시간은 같다고 가정했습니다.
# - 재현한 것: 없습니다. 이 예제는 출처의 숫자를 재현하지 않으며, SavanSys에서는 기판당 패키지 수(표 I)와 공정별 시간 규칙만 가져왔습니다.
# - 이 예제가 더한 것: 키트의 13개 설비군과 re-entrant 경로로 만든 계수표, 범위를 넘을 때 병목이 PI cure 오븐이나 노광기로 옮겨 가는 것을 보이는 다시 풀기, 웨이퍼 대 패널의 shadow price 비교, 노광 시간 민감도.

# %%
# 패널 라인 변형: 같은 설비 대수와 같은 주문, 단위는 웨이퍼 환산 lot
ratio = PKG_PANEL / PKG_WAFER
_, Hp, capp, _, _ = lp_data(kit, ratio)
print(f"packages per substrate {PKG_PANEL} / {PKG_WAFER} = {clean(ratio, 3)} (Lujan 2024 Table I, 6x6 mm package)")
print("hours per wafer-equivalent lot CUP/SNB/RDL2: " + "; ".join(
    f"{g} {clean(Hp[i, 0], 3)}/{clean(Hp[i, 1], 3)}/{clean(Hp[i, 2], 3)}" for i, g in enumerate(G)))
P = report("panel", Hp, capp)
print("stepper EXP raised past its upper end:")
beyond(Hp, capp, iE, [capp[iE], P["rhi"][iE], P["rhi"][iE] + 0.5])


def side(R, i):
    if i in R["rows"]:
        return f"price {clean(R['y'][i])}, range {clean(R['rlo'][i])} .. {clean(R['rhi'][i])} h/day"
    return f"not binding (price 0), uses {clean(R['H'][i] @ R['x'])} of {clean(R['cap'][i])} h/day"


print("wafer line against panel line, same tools and orders:")
for i in sorted(set(W["rows"]) | set(P["rows"])):
    print(f"  {G[i]}: wafer {side(W, i)}; panel {side(P, i)}")
print(f"  output {clean(W['x'].sum())} against {clean(P['x'].sum())} wafer-equivalent lots/day")
# 민감도: 패널의 노광이 패키지당 10 % 짧다면(가정)
_, Hs, caps, _, _ = lp_data(kit, ratio, expose=0.9)
_, zs, xs, ys = solve_highs(profit, Hs, caps, orders)
print(f"sensitivity, exposure 10 % shorter per package: plan " + ", ".join(f"{products[j]} {clean(xs[j])}" for j in range(3))
      + f"; profit {clean(zs)}; binding groups: {', '.join(G[i] for i in binding_rows(ys)) or 'none (all orders met)'};"
      f" EXP uses {clean(Hs[iE] @ xs)} of {clean(caps[iE])} h/day")

# %% [markdown]
# ## 검증
#
# - 키트와의 대조: 계수표에 키트의 투입 속도 하루 18 lot과 비중 0.5, 0.3, 0.2를 넣은 사용률이 키트 자체의 가동률 계산과 13개 설비군 모두 같습니다(최대 차이 0.0).
# - 쌍대 LP(dual LP): SciPy로 쌍대 문제를 따로 풀면 목적값이 웨이퍼 라인 2811.87, 패널 라인 3346.66으로 원문제와 같고, 13개 shadow price의 최대 차이는 0.0입니다. 쌍대의 주문 가치는 웨이퍼 라인 SNB 4.6, 패널 라인 CUP 73.11, SNB 63.11입니다.
# - 기저 계산(basis algebra): 솔버의 ranging을 사용하지 않고 NumPy로 최적 기저를 풀어, 설비군의 시간이 바뀔 때 계획이 비례해 움직이다가 어느 값이 0이나 주문 상한에 닿거나 다른 설비군의 여유가 0이 되는 점을 범위 끝으로 계산했습니다. 웨이퍼 라인의 노광기 21.87시간에서 47.2시간(하한은 CUP의 주문 상한, 상한은 PI cure 오븐), 범프 도금 21.19시간에서 27.18시간(하한은 PI cure 오븐, 상한은 CUP의 주문 상한), 패널 라인의 노광기 17.29시간에서 50.09시간(하한은 RDL2가 0, 상한은 RDL2의 주문 상한)이 HiGHS ranging과 일치합니다.
# - 범위 끝에서 다시 풀기(SciPy): binding 범위의 양 끝마다 0.01시간 안쪽과 바깥쪽에서 다시 풀어 이익의 기울기를 보았습니다. 여섯 끝 모두 안쪽 기울기가 shadow price와 같고 바깥쪽은 다릅니다. 바깥쪽 기울기는 웨이퍼 라인 노광기 38.1과 0.0, 범프 도금 92.7과 0.0, 패널 라인 노광기 115.69와 0.0입니다. 목적계수 범위는 유한한 끝 9곳(웨이퍼 5곳, 패널 4곳)에서 0.01 안쪽은 계획이 같고 바깥쪽은 계획이 바뀝니다. 주문 상한 범위는 양 끝 6곳에서 안쪽 기울기가 주문 가치와 같고, 바깥쪽은 웨이퍼 라인 SNB 63.49와 0.0, 패널 라인 CUP 110.0과 10.0, SNB 100.0과 0.0입니다.
# - 손 계산(축소 문제, 분 단위, 분수로 계산): SNB를 8 lot에 고정하고 범프 도금, 노광기, PI cure 오븐 세 행만 남깁니다. 71.2 CUP + 59.2 RDL2 = 884.8906, 57.5 CUP + 315 RDL2 = 2301.8308이고 행렬식은 19024이므로 CUP 7.4891, RDL2 5.9403입니다. shadow price는 분당 23150 / 19024 = 1.21688과 7728 / 19024 = 0.40622, 곧 시간당 73.01과 24.37입니다. 범프 도금이 t분 늘면 CUP는 315 / 19024 × t, RDL2는 -57.5 / 19024 × t만큼 움직입니다. CUP가 12에 닿는 t = 272.4분(4.54시간)이 상한이고, RDL2가 PI cure 오븐의 한계 1395.7647 / 225 = 6.2034에 닿는 t = -87.0분(1.45시간)이 하한입니다. 범위 밖의 가격은 71.2 × y = 110에서 범프 도금 92.70, 59.2 × y + 225 × y' = 200에서 PI cure 오븐 28.94입니다. 모두 HiGHS와 다시 풀기의 결과와 일치합니다. 자세한 계산은 `examples/22-shadow-price-ranges/VERIFY.md`에 있습니다.
# - discopt 경로와 이전 판의 직접 모델 비교: discopt의 `solve()`와 내보낸 `.mps`를 읽은 HiGHS가 웨이퍼 라인과 패널 라인 모두에서 같은 이익, 계획(제품 3개 모두), shadow price(13개 설비군 모두)를 냅니다. 이전 판의 HiGHS 직접 모델(이익의 부호를 바꿔 최소화)도 같은 계획과 shadow price에, 13개 설비군의 우변 범위, binding 설비군의 양 끝 이익, 제품 3개의 목적계수 범위와 주문 상한 범위에 같은 값을 냅니다.\n# - SciPy `linprog`: 웨이퍼 라인의 이익, 계획, shadow price가 같습니다.\n# - 아래 손 계산: 정확한 분수로 구한 CUP 7.4891 lot, RDL2 5.9403 lot과 두 shadow price가 HiGHS의 값과 같습니다.\n# - 모든 검사는 검사마다 `PASS 이름 (규칙)` 한 줄을 찍고, 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다. 허용오차는 이름 옆에 적습니다(잔차는 기계마다 달라 찍지 않습니다). 키트 검사 `python3 kits/bumping-line/check_kit.py`는 PASS입니다.

# %%
# 독립 검증: SciPy와 NumPy만 사용합니다(HiGHS ranging을 쓰지 않음)
for name, R in (("wafer", W), ("panel", P)):
    yd, wd, zd = dual_lp(profit, R["H"], R["cap"], orders)               # 쌍대 LP
    print(f"{name}: dual LP objective {clean(zd)} (primal {clean(R['z'])}); largest difference in the "
          f"{len(G)} shadow prices {clean(np.abs(yd - R['y']).max(), 9)}; order values w = {np.round(wd, 2)}")
    record(f"{name}: dual LP objective = primal objective", abs(zd - R["z"]) < CHECK_TOL * R["z"], f"relative tol {CHECK_TOL:g}")
    record(f"{name}: dual LP shadow prices = HiGHS prices, all {len(G)} groups", np.abs(yd - R["y"]).max() < CHECK_TOL)
    br, _ = basis_ranges(R["H"], R["cap"], orders, R["x"], R["rows"])     # 기저 계산
    for i in R["rows"]:
        lo, hi, _, _ = br[i]
        print(f"  basis algebra {G[i]}: {clean(lo)} .. {clean(hi)} (HiGHS {clean(R['rlo'][i])} .. {clean(R['rhi'][i])})")
        record(f"{name}: basis algebra {G[i]}: both range ends = HiGHS ranging",
               abs(lo - R["rlo"][i]) < CHECK_TOL and abs(hi - R["rhi"][i]) < CHECK_TOL)
    for i in R["rows"]:                                                   # 범위 끝에서 0.01시간 안쪽과 바깥쪽
        def f(v, i=i, R=R):
            c = R["cap"].copy(); c[i] = v
            return solve_scipy(profit, R["H"], c, orders)[0]
        for end, label in ((R["rlo"][i], "lower"), (R["rhi"][i], "upper")):
            left, right = slopes(f, end)
            inside, outside = (right, left) if label == "lower" else (left, right)
            print(f"  re-solve {G[i]} {label} end +/- {STEP:g} h: slope inside {clean(inside)}, outside {clean(outside)}")
            record(f"{name}: re-solve {G[i]} {label} end: slope inside = shadow price, outside differs",
                   abs(inside - R["y"][i]) < CHECK_TOL and abs(inside - outside) > 1e-3,
                   f"slope tol {CHECK_TOL:g}, outside differs by more than 1e-3")
    for j in range(3):                                                    # 이익 범위 끝에서 0.01 안쪽과 바깥쪽
        for end, sgn in ((R["clo"][j], -1), (R["chi"][j], 1)):
            if abs(end) >= BIG:
                continue
            plans = [solve_scipy(np.where(np.arange(3) == j, end + side * STEP, profit), R["H"], R["cap"], orders)[1]
                     for side in (-sgn, sgn)]
            record(f"{name}: re-solve {products[j]} profit {'lower' if sgn < 0 else 'upper'} end: plan unchanged inside, changed outside",
                   np.allclose(plans[0], R["x"], atol=CHECK_TOL) and not np.allclose(plans[1], R["x"], atol=CHECK_TOL),
                   f"plan tol {CHECK_TOL:g}")
    for j in range(3):                                                    # 주문 상한 범위의 양 끝
        if R["x"][j] < orders[j] - TOL:
            continue
        def g(v, j=j, R=R):
            o = orders.copy(); o[j] = v
            return solve_scipy(profit, R["H"], R["cap"], o)[0]
        for end, label in ((R["blo"][j], "lower"), (R["bhi"][j], "upper")):
            left, right = slopes(g, end)
            inside, outside = (right, left) if label == "lower" else (left, right)
            print(f"  re-solve {products[j]} order ceiling {label} end: slope inside {clean(inside)}, outside {clean(outside)}")
            record(f"{name}: re-solve {products[j]} order ceiling {label} end: slope inside = order value, outside differs",
                   abs(inside - R["rc"][j]) < CHECK_TOL and abs(inside - outside) > 1e-3,
                   f"slope tol {CHECK_TOL:g}, outside differs by more than 1e-3")
print("cost ranges: plan unchanged 0.01 inside every finite end, changed 0.01 outside")

# 손 계산(분 단위, 분수): SNB 8 lot 고정, 범프 도금, 노광기, PI cure 오븐 세 행
a1C, a1R = Fraction(712, 10), Fraction(592, 10)           # 범프 도금 분/lot: CUP 66 + 4 + 1.2, RDL2 54 + 5.2
a2C, a2R = Fraction(115, 2), Fraction(315)                # 노광기 분/lot: CUP 50 + 7.5, RDL2 3 x 40 + 3 x 50 + 6 x 7.5
a3R = Fraction(225)                                       # PI cure 오븐 분/lot: RDL2 3 x 300 / 4
cP = 1440 * Fraction(50, 53)
cE = 2 * 1440 * Fraction(100, 103) - 2 * Fraction(24, 336) * 240
cC = 1440 * Fraction(200, 204) - Fraction(24, 720) * 480
b1, b2 = cP - a1R * 8, cE - a2C * 8
det = a1C * a2R - a1R * a2C
C = (a2R * b1 - a1R * b2) / det
R_ = (a1C * b2 - a2C * b1) / det
yP, yE = (110 * a2R - a2C * 200) / det, (a1C * 200 - a1R * 110) / det
print(f"hand: {float(b1):.4f}, {float(b2):.4f}, determinant {det}; CUP {float(C):.4f}, RDL2 {float(R_):.4f}")
print(f"hand: prices per minute {110 * a2R - a2C * 200} / {det} = {float(yP):.5f} and {a1C * 200 - a1R * 110} / {det}"
      f" = {float(yE):.5f}, per hour {float(60 * yP):.2f} and {float(60 * yE):.2f}")
t_hi = (12 - C) * det / a2R
t_lo = -(cC / a3R - R_) * det / a2C
print(f"hand: PLB upper end t = {float(t_hi):.1f} min ({float(t_hi / 60):.2f} h); CUR limit {float(cC):.4f} / {a3R}"
      f" = {float(cC / a3R):.4f}, lower end t = {float(t_lo):.1f} min ({float(-t_lo / 60):.2f} h)")
y2 = Fraction(110) / a1C
print(f"hand: past the PLB lower end PLB {float(60 * y2):.2f}, CUR {float(60 * (200 - a1R * y2) / a3R):.2f} per hour")

# HiGHS 직접 모델(이전 판의 정식화)과 비교: 계획, shadow price, 모든 범위
for R in (W, P):
    hd, zdir, xdir, ydir = solve_direct(profit, R["H"], R["cap"], orders)
    (dlo, dhi, dzlo, dzhi), (dclo, dchi), (dblo, dbhi) = ranging_direct(hd, len(products), len(G))
    R["direct"] = dict(z=zdir, x=xdir, y=ydir, rlo=dlo, rhi=dhi, zlo=dzlo, zhi=dzhi, clo=dclo, chi=dchi, blo=dblo, bhi=dbhi)

print("\n== 검증 ==")
close = lambda a, b, tol=VS_TOL: bool(np.all(np.abs(np.asarray(a, float) - np.asarray(b, float)) <= tol * (1 + np.abs(np.asarray(b, float)))))
fin = lambda a: np.where(np.abs(a) >= BIG, np.sign(a) * BIG, a)
for R in (W, P):
    name, d, rd, xd = R["name"], R["direct"], R["rd"], R["xd"]
    pr = np.array([rd.constraint_duals[f"hours_{g}"] for g in G], float).ravel() + 0.0
    record(f"{name}: plan feasible (13 rows, 0 <= x <= orders)",
           bool(np.all(R["H"] @ R["x"] <= R["cap"] + TOL) and np.all(R["x"] >= -TOL) and np.all(R["x"] <= orders + TOL)), f"tol {TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: profit", close(rd.objective, R["z"]), f"tol {VS_TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: plan, every product", close(np.asarray(rd.value(xd)), R["x"]), f"tol {VS_TOL:g}")
    record(f"{name}: discopt solve = HiGHS on the exported file: shadow prices, all {len(G)} groups", close(pr, R["y"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: profit", close(d["z"], R["z"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: plan, every product", close(d["x"], R["x"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: shadow prices, all {len(G)} groups", close(d["y"], R["y"]), f"tol {VS_TOL:g}")
    b = R["rows"]
    record(f"{name}: direct HiGHS build: right-hand-side ranges and profit at the ends, binding groups",
           close(d["rlo"][b], R["rlo"][b]) and close(d["rhi"][b], R["rhi"][b]) and close(d["zlo"][b], R["zlo"][b]) and close(d["zhi"][b], R["zhi"][b]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: right-hand-side ranges, all {len(G)} groups", close(d["rlo"], R["rlo"]) and close(d["rhi"], R["rhi"]), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: cost ranges, every product", close(fin(d["clo"]), fin(R["clo"])) and close(fin(d["chi"]), fin(R["chi"])), f"tol {VS_TOL:g}")
    record(f"{name}: direct HiGHS build: order-ceiling ranges, every product", close(fin(d["blo"]), fin(R["blo"])) and close(fin(d["bhi"]), fin(R["bhi"])), f"tol {VS_TOL:g}")
sp = solve_scipy(profit, W["H"], W["cap"], orders)
record("wafer: SciPy linprog: profit, plan (every product), shadow prices (all groups)",
       close(sp[0], W["z"], CHECK_TOL) and close(sp[1], W["x"], CHECK_TOL) and close(sp[2], W["y"], CHECK_TOL), f"tol {CHECK_TOL:g}")
record("hand derivation, reduced case (exact fractions): CUP and RDL2 lots/day = plan",
       close([float(C), float(R_)], [W["x"][0], W["x"][2]], CHECK_TOL), f"tol {CHECK_TOL:g}")
record("hand derivation, reduced case: prices of PLB and EXP per hour = HiGHS prices",
       close([float(60 * yP), float(60 * yE)], [W["y"][iP], W["y"][iE]], CHECK_TOL), f"tol {CHECK_TOL:g}")
failed = []
for name, ok, rule in CHECKS:
    print(f"{'PASS' if ok else 'FAIL'} {name} ({rule})")
    if not ok:
        failed.append(name)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
#
# - 키트의 모든 숫자(설비 대수, 공정 시간, MTBF와 MTTR, PM 주기와 시간, 셋업, 배치 크기)와 이 예제의 lot당 이익(110, 100, 200)과 주문(12, 8, 7)은 가정입니다. 실제 라인이나 회사 데이터와 대조하지 않았습니다.
# - 범위는 값 하나만 바뀔 때의 범위입니다. 두 설비군이 동시에 바뀔 때의 범위는 구하지 않았습니다.
# - 범위 끝 정확히 그 값에서는 계획이 퇴화(degenerate)해 솔버가 어느 쪽 가격을 반환할지 정해지지 않습니다. 이 실행에서는 노광기 47.2시간에서 새 기저의 가격(범프 도금 92.7, PI cure 오븐 28.94)이 나왔습니다. 범위 끝에서는 값이 아니라 양쪽 기울기를 비교해야 합니다.
# - LP는 평균 시간의 계획입니다. 공정 시간의 변동, 고장의 순간, 대기열, 큐타임, 배치가 덜 찬 경우, lot의 정수 조건은 넣지 않았습니다. 가동률 100 %인 계획은 실제로는 대기가 길어져 지킬 수 없습니다. 실제로 지킬 수 있는 가동률은 대기를 다루는 모델(카드 18의 WIP와 대기 모델 등)의 질문입니다.
# - 셋업은 노광기의 레티클 교체를 방문의 절반에서 15분으로 고정했고, 순서에 따른 셋업은 없습니다. PM은 평균 몫으로만 들어갑니다.
# - 패널 변형의 가정: 기판당 패키지 수의 비 4.025는 SavanSys의 6x6 mm fan-out 패키지 예에서 가져왔으며 키트의 제품에 맞춘 값이 아닙니다. 노광 시간이 패키지당 같다는 규칙은 2016 논문의 "approximately the same"에 근거하며, 2016 논문은 직사각형 패널에서 노광 횟수를 더 줄일 여지도 적었습니다. 검사, coat, 현상, descum, strip, cure, reflow의 패널 시간, PM, 설비 대수, 가용도, 패키지당 이익과 주문은 가정입니다. 두 논문 모두 노광 시간, 설비 대수, 처리 속도의 숫자를 주지 않습니다. 600x600 mm 패널은 풀지 않았습니다.
# - 키트의 제품은 고객 웨이퍼 위의 bump와 fan-in RDL이므로 패널로 옮길 수 없습니다. 패널 변형은 설비 시간 구조의 비교이며 공정 전환의 제안이 아닙니다.
# - 패키지당 비용, 수율, 투자비는 다루지 않았습니다. Lujan 2024는 작은 수율 하락이 패널의 비용 절감을 없앨 수 있다고 적었습니다(8절 인용).
# - CAPS 논문의 본문은 열지 못했고 저자 슬라이드만 인용합니다. 슬라이드의 주장은 저자의 주장이며 독립 평가가 아닙니다.
# - 회사 제품이나 데이터로 시험한 결과가 아닙니다.
#
# ## 교육자료
#
# **방법(교재).**
# - MIT OpenCourseWare 15.053 Optimization Methods in Management Science, Spring 2013, 강의 6 "Sensitivity analysis and shadow prices", James Orlin (MIT Sloan). 슬라이드 50쪽. 카드 1이 활용한 강의와 같습니다.
# - URL: https://ocw.mit.edu/courses/15-053-optimization-methods-in-management-science-spring-2013/resources/mit15_053s13_lec6/ . 라이선스: CC BY-NC-SA 4.0(사이트 표기, 2026-12-11 다시 확인).
# - 해당 부분: 24쪽 shadow price의 정의와 유효 범위, 25쪽 허용 증가와 허용 감소로 범위를 읽는 방법(예: 3.6 ≤ ND ≤ 20.6). 강의는 스프레드시트 솔버의 민감도 보고서로 설명하고, 이 예제는 같은 정보를 HiGHS ranging에서 읽습니다.
# - 인용(원문 그대로, 2026-12-11 PDF를 다시 내려받아 확인):
#   - 24쪽: "The Shadow Price of the i-th constraint is ONLY valid within the RHS range of the i-th constraint."
#   - 25쪽: "Shadow Price is valid if the RHS number ND of new drives satisfies: 3.6 ≤ ND ≤ 20.6"
#   - 25쪽: "It also doesn’t tell you what happens if the RHS change is not in the allowable range."
# - 이 예제가 더한 것: 강의가 알려 주지 않는다고 한 "범위를 벗어나면 무슨 일이 생기는가"를 다시 풀어 보입니다(노광기 위로는 PI cure 오븐, 범프 도금 위로는 CUP 주문, 범프 도금 아래로는 PI cure 오븐).
#
# **실무 사례의 틀.**
# - Bermon, S. and Hood, S. J., "Capacity Optimization Planning System (CAPS)", Interfaces 29(5), 31-50, 1999, https://doi.org/10.1287/inte.29.5.31 (논문 본문은 열지 못했습니다). 같은 저자의 IBM 슬라이드 https://public.dhe.ibm.com/software/es/info/caps.pdf (이용 조건 표기 없음, PDF 12쪽)를 2026-12-11에 다시 열어 인용했습니다. 이 예제는 CAPS를 재현하지 않으며, 슬라이드가 설명하는 틀(제품이 설비군을 두고 경쟁하는 LP, 병목 설비군 식별)만 키트의 가정 값으로 다시 만든 것입니다.
#   - PDF 2쪽: "CAPS finds the volume mix of products to maximize profit, constrained by the exisiting tool capacity, or identifies the tool capacity required to manufacture a speciifed mix of products." (철자 오류는 원문)
#   - PDF 9쪽: "increment bottleneck tools for max increase in production."
#
# **패널 변형의 규칙(비용 모델이며 최적화가 아님).** 두 논문 모두 2026-12-11에 imapsource.org의 PDF를 열어 읽었습니다. 이용 조건은 표기되지 않았으며 링크와 짧은 인용만 사용합니다. 두 논문은 activity based cost model이며, 이 예제는 그 비용 결과를 사용하지 않고 공정별 시간 규칙과 기판당 패키지 수만 활용합니다.
# - Lujan, A. (SavanSys Solutions), "Panel-level Fan-out: Relationship Between Panel Size and Cost Reduction", IMAPS 2024 Symposium, Boston, pp. 00254-00259, https://imapsource.org/article/129618 .
#   - 00254-00255쪽, II절: "All dielectric and photoresist exposures take longer per panel than they do per wafer; a stepper is assumed for all scenarios, but since a panel is larger and exceeds the standard reticle size, the exposure throughput is affected"
#   - 00255쪽, II절: "Etching and plating equipment is assumed to be more expensive for handling panels (but throughput is unchanged)"
#   - 00255쪽, 표 I "Die per Wafer/Panel – 6x6mm Package": 300mm 1473, 515x510mm 5929, 600x600mm 8100. 이 예제는 1473과 5929를 활용합니다.
#   - 00256쪽, III.C절: "A panel line might only have to run at 60% utilization to meet the volume demands of the product, rather than a wafer line which might run at 85%." 이 예제의 패널 가동률(노광기 외 13.4 %에서 82.7 %)은 다른 제품과 다른 가정의 값이므로 이 문장과 비교할 수 없으며, 방향만 같습니다.
#   - 00259쪽, VI절: "Analysis showed that a small yield drop due to using large panels has the potential to erode any process cost savings gained from building more packages at once."
# - Palesko, C. and Lujan, A. (SavanSys Solutions), "Cost Comparison of Fan-out Wafer-Level Packaging to Fan-out Panel-Based Packaging", IMAPS 2016, 49th International Symposium on Microelectronics, Pasadena, pp. 000180-000184, https://imapsource.org/article/57464 .
#   - 000180쪽, 초록: "The surface area of a 370mm x 470mm panel is 1,739 sq.cm. compared to 706 sq.cm. for a 300mm wafer."
#   - 000183쪽, III.E절: "In particular, if the imaging is done with a stepper, the throughput per package will be approximately the same with a panel versus a wafer since more exposures will be required on a panel."
#   - 000183쪽, III.E절: "The time required to perform the pure batch processes such as sputtering and plating should be the same, but the equipment cost may be higher and the panel capacity may be lower compared to batch processing for wafers."
# - 무대의 출처는 키트의 `kits/bumping-line/README.md`에 있습니다. 이 편의 LP는 키트의 큐타임 구간과 그 출처(특허)를 사용하지 않습니다.
# - 도구 문서(보조): HiGHS의 `Highs.getRanging()`.
