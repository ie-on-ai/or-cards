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
# # 카드 25. 도금 설비 정비 시점과 descum 뒤 큐타임 (MDP, value iteration)
#
# 이 노트북은 요약(`summaries/25.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다(함수는 `model.py`의 것을 그대로 옮겼습니다).
# 숫자는 공통 합성 키트(`kits/bumping-line/`)의 가정 값이며 실제 라인의 값이 아닙니다.
#
# 선행 카드: 카드 21 (설비 유지보수와 교체 (Markov chain, renewal-reward))
#
# ## 문제
#
# "범프 도금 설비는 웨이퍼 1500장을 처리할 때마다 양극과 필터를 바꿔야 하고, 바꾸는 동안 4시간 섭니다. 정비 계획상 예정보다 300장까지는 일찍 해도 됩니다. descum을 마친 lot은 8시간 안에 도금을 시작해야 하고, 넘기면 다시 descum해야 합니다. 그래서 도금 앞에 6 lot이 기다리면 descum에 더 넣지 않습니다. 도금을 세우면 기다리던 lot은 그만큼 더 기다립니다. 허용된 여유 안에서 언제 도금을 세워야 하루 도금 lot이 가장 많고 다시 descum하는 lot이 적습니까? 정해진 매수에 닿는 순간 세우는 것보다 얼마나 낫습니까? 대기 lot이 적을 때 세우라는 간단한 규칙으로는 얼마나 얻습니까?"
#
# 카드 21은 설비 한 대의 상태만 보고 교체 시점을 정했습니다. 이 편은 도금 설비의 정비 시점을 앞 설비(descum)의 상태와 큐타임(q-time) 구간의 대기 lot 수까지 보고 정합니다. 무대는 OR 트랙의 공통 합성 키트 `kits/bumping-line/`이고, 모든 숫자는 가정한 값입니다. 방법(MDP와 value iteration)은 Geurtsen, Adan, Atan(2022)의 것이며, 그 논문의 무대(다이 본드, 와이어 본드, 몰드 라인)는 쓰지 않습니다.

# %% [markdown]
# ## 모델
#
# **무대(키트에서 읽는 값, 모두 가정).** 키트의 descum(DSC) → 범프 도금(PLB) 구간과 큐타임 구간 Q2입니다. 예제는 키트를 읽기 전에 키트 검사(`check_kit.validate`)를 돌립니다.
# - 한 단계(step)는 범프 도금 설비가 lot 하나를 처리하는 평균 시간 60분입니다(CUP 66분이 비중 0.5, SNB와 RDL2 54분이 합쳐 0.5인 가중 평균). 하루는 24단계입니다.
# - 정비: 양극과 필터 교체를 1500장(60 lot)마다 하고, 300장(12 lot)까지 일찍 할 수 있으며, 240분(4단계) 걸립니다.
# - 큐타임: descum이 끝나고 도금이 시작될 때까지 480분(8단계) 안이어야 하고, 넘으면 다시 descum합니다(US 8,609,526).
# - 구간 상한: US 6,647,307의 식 (1) SW = λ × QT로는 시간당 1 lot × 8시간 = 8 lot입니다. 키트는 도금 정지에 대비해 2 lot을 빼고 6 lot을 씁니다. 구간에 6 lot이 있으면 descum은 멈춥니다(blocked).
# - 고장: descum은 MTBF 40시간, MTTR 2시간, 도금은 50시간과 3시간입니다. 논문처럼 가동과 정지 시간을 지수분포로 보고, 한 단계 안에 상태가 끝날 확률을 1 - e^(-단계/평균)으로 바꿉니다. descum은 가동 0.0247, 정지 0.3935, 도금은 가동 0.0198, 정지 0.2835입니다. 정지는 단계 끝에만 끝나므로 모델 안의 평균(1/확률)은 descum 가동 40.5시간과 정지 2.54시간, 도금 50.5시간과 3.53시간입니다.
#
# **논문에서 가져온 구조(방법).**
# - 설비 2대(M1 = descum, M2 = 도금)와 버퍼 1개(큐타임 구간)입니다. 두 설비는 단계마다 lot 하나씩 같은 속도로 처리합니다(논문 가정). 키트의 descum은 lot당 30분이고 가동률 57.0 %로 여유가 있지만, 모델은 그 속도를 쓰지 않고 막힌 descum의 생산을 잃은 것으로 셉니다.
# - 상태: 한도까지 남은 lot 수, 구간 대기 lot 수, descum 상태, 도금 상태, 정비 중이면 남은 단계 수입니다.
# - 행동: 계속(C) 또는 지금 정비(PM). 한도까지 12 lot 이하이면 정비할 수 있고 0이면 반드시 합니다. 일찍 해도 다음 한도는 원래 계획 위치에 그대로 두므로(논문 2절, 그림 4) 장기 정비 횟수는 늘지 않습니다.
# - 한 단계 안의 순서(이전 초안과 같은 규칙): 도금은 가동 중이고 정비 중이 아니며 받을 lot이 있으면 하나 처리합니다. lot은 구간에서 받고, 구간이 비었으면 가동 중인 descum에서 바로 받습니다. descum은 가동 중이면 하나 만들되, 구간이 6 lot이고 도금이 받지 않으면 멈춥니다.
# - 해석 A(주 모델): 정비를 고른 단계부터 4단계 동안 도금이 서고, 진행 중이던 도금 고장은 정비에 포함됩니다(수리를 정비와 함께 한다고 봅니다). 정비 뒤 도금은 가동 상태에서 다시 시작합니다. 해석 B(민감도): 정비를 고른 단계는 평소대로 돌고 그 뒤 4단계 정비합니다.
# - 풀이: Tijms의 장기 평균 보상용 value iteration(논문 알고리즘 1)을 numpy와 scipy sparse 행렬로 직접 구현했습니다. 하한과 상한의 차이가 0.01 % 이내이면 멈춥니다.
#
# **이 예제가 더한 큐타임 항.**
# - 정비를 시작할 때 구간에 x lot이 있으면 그 lot은 모두 적어도 x + 4단계를 기다립니다. 한 단계에 lot은 최대 하나 들어오고 구간은 선입선출이기 때문입니다(j번째로 늦게 들어온 lot은 적어도 j단계 전에 들어왔고, 줄의 k번째 lot은 적어도 4 + k - 1단계 뒤에 도금을 시작합니다). 그래서 x + 4 > 8, 곧 x가 5 이상이면 x lot 모두 다시 descum해야 합니다. 이 lot을 "늦은 lot"이라 부릅니다.
# - 보상은 도금한 lot 수에서 W × 늦은 lot 수를 뺀 값입니다. W = 1(주 모델): 다시 descum하면 descum 한 단계를 쓰고, 같은 속도 모델에서 그것은 최대 lot 하나의 생산입니다. W = 0은 논문의 목적(생산량만)입니다. W = 5는 특허가 적은 형상 변화 위험을 무겁게 본 가정 값입니다.
# - 상태를 늘리지 않고 정비 행동의 보상에 항 하나만 더하므로 MDP에 그대로 들어갑니다. 이 수는 하한입니다. 실제 대기는 더 길 수 있고, 정비 뒤 도금이 다시 설 수 있으며, 정비 중에 들어온 lot도 늦을 수 있습니다.
# - 모든 lot의 대기 시간을 정확히 따지려면 지난 8단계 동안 lot이 들어왔는지(최대 2^8 = 256가지)를 상태에 넣어야 해서 상태 수가 그만큼 곱해집니다. 그래서 넣지 않았고, 실제 재-descum은 Monte Carlo가 lot마다 셉니다.
#
# **비교한 단순 규칙(이 예제가 정한 것).**
# - 시간 기준: 정비가 끝나고 60단계(60시간)가 지나면 정비합니다. 논문이 적은 실제 라인의 관행(N시간마다 클리닝)에 해당합니다.
# - 한도에서 정비: 한도까지 0 lot일 때만 합니다. 논문 표 2의 비교 기준입니다.
# - 구간이 비었을 때: 여유 안에서 구간이 0 lot이면 합니다.
# - 구간 4 lot 이하일 때(큐타임 규칙): 여유 안에서 x + 4 ≤ 8, 곧 늦은 lot이 생기지 않으면 바로 합니다.
# - 정비 없음: 두 설비와 구간만 있는 경우의 생산량, 곧 상한입니다.
#
# OR 분류: Markov decision process(장기 평균 보상), 동적계획법(value iteration). 검증에 policy iteration, LP, Monte Carlo를 씁니다.
#
# ### 입력 자료
# 공통 합성 키트(`kits/bumping-line/line.json`)에서 읽은 값입니다. 모두 가정한 값이며 실제 라인의 값이 아닙니다.
#
# | 항목 | 기호 | 값 | 단위 |
# |---|---|---:|---|
# | 한 단계 길이(도금 lot 하나의 평균 처리 시간) | | 60 | 분 |
# | 정비 주기(양극과 필터 교체) | $P$ | 60 (1500장) | lot |
# | 앞당길 수 있는 여유 | $F$ | 12 (300장) | lot |
# | 정비 시간 | $D$ | 4 (240분) | 단계 |
# | 큐타임 | $Q$ | 8 (480분) | 단계 |
# | 구간 상한 | $B$ | 6 | lot |
# | descum이 가동에서 정지로 끝날 확률 / 정지에서 가동으로 | | 0.0247 / 0.3935 | 단계당 |
# | 도금이 가동에서 정지로 끝날 확률 / 정지에서 가동으로 | | 0.0198 / 0.2835 | 단계당 |
# | 다시 descum하는 lot 하나의 손실 | $W$ | 1 (비교용 0과 5) | lot |
# | value iteration 종료 허용치 | $\varepsilon$ | 0.0001 | 상대값 |
#
# ### 수식
# 이 카드는 선형계획이 아니라 Markov decision process이므로, 수식은 한 단계의 흐름, 보상, 장기 평균 보상의 Bellman 방정식, value iteration의 종료 규칙, 정책 평가, 그리고 세 번째 방법인 LP입니다(해석 A).
#
# $$
# \begin{aligned}
# m_2 &= \mathbf{1}[a_2 = U]\; \mathbf{1}[x > 0 \,\lor\, a_1 = U] && \text{(plating takes a lot, no PM)} \\
# m_1 &= \mathbf{1}[a_1 = U]\; \mathbf{1}[x < B \,\lor\, m_2 = 1] && \text{(descum makes a lot)} \\
# x' &= x + m_1 - m_2, \quad n' = n - m_2 && \text{(zone and lots to the limit)} \\
# \mathrm{late}(x) &= x \cdot \mathbf{1}[x + D > Q] && \text{(lots that expire at a PM start)} \\
# r(s, C) &= m_2, \quad r(s, \mathrm{PM}) = -W\, \mathrm{late}(x), \quad n' = n + P && \text{(reward, next limit as planned)} \\
# A(s) &= \begin{cases} \{C, \mathrm{PM}\} & 1 \le n \le F \\ \{\mathrm{PM}\} & n = 0 \\ \{C\} & \text{otherwise} \end{cases} && \text{(actions)} \\
# g + h(s) &= \max_{a \in A(s)} \Big\{ r(s, a) + \sum_{s'} P_a(s, s')\, h(s') \Big\} && \forall\, s \quad \text{(Bellman, average reward)} \\
# V_{k+1}(s) &= \max_{a \in A(s)} \Big\{ r(s, a) + \sum_{s'} P_a(s, s')\, V_k(s') \Big\} && \forall\, s \quad \text{(value iteration)} \\
# \underline{g}_k &= \min_s \left( V_{k+1} - V_k \right), \quad \overline{g}_k = \max_s \left( V_{k+1} - V_k \right) && \text{(bounds on } g \text{)} \\
# \overline{g}_k - \underline{g}_k &\le \varepsilon\, \underline{g}_k && \text{(stop)} \\
# \pi^{\top} P_{\sigma} &= \pi^{\top}, \quad \mathbf{1}^{\top} \pi = 1, \quad g_\sigma = \pi^{\top} r_\sigma && \text{(evaluate a policy } \sigma \text{)} \\
# \max_{y \ge 0} \; \sum_{s, a} r(s, a)\, y_{sa} \quad \text{s.t.} \quad & \sum_{a} y_{s'a} = \sum_{s, a} P_a(s, s')\, y_{sa} \;\; \forall\, s', \quad \sum_{s, a} y_{sa} = 1 && \text{(LP over state-action frequencies)}
# \end{aligned}
# $$
#
# 여기서
# - $s = (n, x, a_1, a_2)$는 생산 상태입니다. $n$은 정비 한도까지 남은 lot 수, $x$는 큐타임 구간의 대기 lot 수, $a_1, a_2 \in \{U, D\}$는 descum과 도금의 가동(U)과 정지(D)입니다. 정비 중에는 남은 정비 단계 수가 상태에 들어가며, 그 상태에서는 $m_2 = 0$이고 도금 정지가 정비에 포함됩니다.
# - $m_1, m_2$는 한 단계에 descum이 만든 lot 수와 도금이 처리한 lot 수(0 또는 1)이고, $P_a(s, s')$는 행동 $a$를 고를 때의 전이확률(고장과 복구의 확률 포함)입니다. $C$는 계속, $\mathrm{PM}$은 지금 정비입니다.
# - $g$는 단계당 장기 평균 보상, $h$는 상태의 상대 가치입니다. 보상은 도금한 lot 수에서 $W \times$ 늦은 lot 수를 뺀 값입니다. $W = 0$은 논문의 목적(생산량만)입니다.
# - $V_k$는 $k$번째 반복의 가치, $\sigma$는 정책, $P_\sigma$와 $r_\sigma$는 그 정책의 전이행렬과 보상, $\pi$는 정책의 정상 분포, $y_{sa}$는 LP의 결정 변수(정상 상태에서 상태 $s$에서 행동 $a$를 고르는 빈도)입니다.
# - 아래 코드의 `flow()`가 $m_1, m_2$, `build()`가 $P_a$, $r$, late, $A(s)$를, `value_iteration()`이 $V_k$와 종료 규칙을, `evaluate()`가 정책 평가를, `policy_iteration()`이 Bellman 방정식을 직접 푸는 방법을, `lp_highs()`가 LP를 구현합니다. `EPS`가 $\varepsilon$, `W_MAIN`과 `W_ALT`가 $W$입니다.
#
#
# ## 도구와 버전
#
# - numpy 2.5.4, scipy 1.18.1, HiGHS 1.16.0(highspy 1.16.0), Python 3.12.12. 이 판들을 `requirements.txt`에 고정해 실행했습니다(PyPI 공개일: numpy 2026-10-10, scipy 2026-08-21, highspy 2026-11-11). 2026-12-11에 PyPI의 최신 판은 numpy 2.5.5, scipy 1.18.1, highspy 1.16.1이었습니다. 셋을 고정했고 임시 환경에 다른 패키지는 설치되지 않습니다.
# - 라이선스(PyPI 메타데이터): numpy BSD-3-Clause 등, scipy BSD, highspy MIT.
# - 키트 검사 `check_kit.py`는 표준 라이브러리만 씁니다. MDP 전용 라이브러리는 쓰지 않았고, value iteration과 policy iteration은 직접 구현했으며 LP만 HiGHS가 풉니다.
# - 실행: `bash run.sh`가 uv로 임시 환경을 만들어 `model.py`를 실행합니다. 18코어 Apple M5 Max에서 35~44초입니다(직접 실행과 검사 스크립트 안의 실행 모두). CPU 시간 약 437초의 대부분은 논문 사례 1728번 풀이이며, CPU 코어 수만큼 프로세스를 나눠 동시에 풉니다.
# - 데이터를 내려받지 않습니다.

# %%
# 같은 폴더 model.py의 정의를 그대로 옮긴 것입니다: 키트 읽기, 한 단계의 규칙, 상태와 전이행렬, 세 가지 풀이, Monte Carlo, 정책 표시, 논문의 축소 문제.
import itertools
import math
import multiprocessing
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import highspy
import numpy as np
import scipy
import scipy.sparse as sp
import scipy.sparse.linalg as spl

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

UP, DOWN = 0, 1
LIMIT_S = 600.0                       # 한 번의 value iteration과 HiGHS LP에 허용하는 시간(초). 카드 규모에서는 몇 초 걸립니다
EPS = 1e-4                            # "The tolerance in the VI algorithm ... is set to 0.01%" (paper p. 3117)
W_MAIN, W_ALT = 1.0, (0.0, 5.0)       # lots of output charged per re-descum lot (assumed); 0 = the paper's objective
# The paper's toy problem (sec. 4.1): 20 products/s x 200 s per step; end probabilities 0.26/0.74 and 0.15/0.85
UNIT = 20 * 200
PAPER_T1 = np.array([[0.74, 0.26], [0.74, 0.26]])
PAPER_T2 = np.array([[0.85, 0.15], [0.85, 0.15]])
GRID_K = dict(P=[100, 120, 140, 160, 180, 200], F=[40, 60, 80], b=[12, 16, 20, 24, 28, 32, 36, 40])   # Table 1, k
GRID_D = [600, 1200, 1800, 2400, 3000, 3600]                       # Table 1, d (read as seconds)
FIG6 = (200, 80, 40, 3000)                                         # Figure 6: p=200k, f=80k, b=40k, d=3000
TABLE2 = {"min": (0.002, 5.701, 2.620, 2.274, -23.065), "mean": (1.129, 0.937, -31.875, -7.928, -56.158),
          "max": (3.318, -3.112, -82.143, -37.238, -90.225)}       # Table 2, p. 3118
COLS = ("throughput", "buffer", "buffer start", "buffer during", "window")


def stop(message):
    """끝나지 않은 풀이의 결과는 출력하지 않고 비정상 종료합니다."""
    print("ERROR:", message, flush=True)
    sys.exit(1)


def two_state(mtbf_steps, mttr_steps):
    """Per-step transition matrix of an up/down machine with exponential up and down times (the paper's rule):
    an up state ends within one step w.p. 1 - exp(-1/MTBF), a down state w.p. 1 - exp(-1/MTTR)."""
    pu, pd = 1 - math.exp(-1 / mtbf_steps), 1 - math.exp(-1 / mttr_steps)
    return np.array([[1 - pu, pu], [pd, 1 - pd]])


def segment(kit):
    """The descum -> bump plating pair of the kit in steps of one mean plating lot (the paper's step is
    'the time step t multiplied by the machine speed')."""
    problems = check_kit.validate(kit)
    if problems:
        raise SystemExit("kit check failed: " + "; ".join(problems))
    g = {x["id"]: x for x in kit["tool_groups"]}
    win = next(w for w in kit["qtime_windows"] if w["id"] == "Q2")
    v, t = check_kit.visits(kit)
    step = t["PLB"] / v["PLB"]                                    # visit-weighted mean bump-plating time per lot
    pm = next(p for p in g["PLB"]["pm"] if p["name"] == "anode and filter change")
    lot = kit["line"]["lot_size_wafers"]
    whole = lambda a, b: int(a // b) if a % b == 0 else sys.exit(f"{a} is not a whole number of {b}")
    T = lambda gid: two_state(g[gid]["availability"]["mtbf_h"] * 60 / step, g[gid]["availability"]["mttr_h"] * 60 / step)
    return dict(step=step, P=whole(pm["every_wafers"], lot), F=whole(pm["early_window_wafers"], lot),
                B=win["wip_cap_lots"], D=whole(pm["duration_min"], step), Q=whole(win["max_wait_min"], step),
                T1=T("DSC"), T2=T("PLB"), per_day=1440 / step, lot=lot)


def flow(x, a1, a2, B, on):
    """One step: plating takes one lot (from the zone, or straight from descum if the zone is empty) when it is up
    and not in PM; descum makes one lot when it is up, unless the zone is at its cap and plating takes nothing."""
    m2 = on and a2 == UP and (x > 0 or a1 == UP)
    m1 = a1 == UP and (x < B or m2)
    return int(m1), int(m2)


def build(P, F, B, D, T1, T2, Q=None, clock=False, run_first=False):
    """States (n left to the limit, zone x, M1, M2) plus PM states (steps left r, n, x, M1). Actions: continue, or
    PM (allowed when n <= F, forced at n = 0; the next limit stays as planned). clock=True counts n down every step
    (the time-based rule). run_first=True is reading B: a PM chosen at n >= 1 starts after this step has run.
    pen = lots in the zone when the PM starts if x + D > Q (they wait at least x + D steps), else 0."""
    N, W, rf = P + F, B + 1, int(run_first)
    nprod = (N + 1) * W * 4
    S = nprod + (D - 1 + rf) * (F + 1 + rf) * W * 2
    prod = lambda n, x, a1, a2: ((n * W + x) * 2 + a1) * 2 + a2
    cln = lambda r, n, x, a1: nprod + (((r - 1) * (F + 1 + rf) + n - P + rf) * W + x) * 2 + a1
    C, M = [], []
    rew, rewP, pen, xs, ns = np.zeros(S), np.zeros(S), np.zeros(S), np.zeros(S, int), np.zeros(S, int)
    canC, canP = np.ones(S, bool), np.zeros(S, bool)
    late = lambda x: x if Q is not None and x + D > Q else 0

    def pm_step(out, s, n, x2, a1, r_left):                 # plating is in PM during this step
        for b1 in (UP, DOWN):
            if r_left > 0:
                out.append((s, cln(r_left, n, x2, b1), T1[a1, b1]))
            else:                                           # PM done: plating restarts as from "up"
                out += [(s, prod(n, x2, b1, b2), T1[a1, b1] * T2[UP, b2]) for b2 in (UP, DOWN)]

    for n, x, a1, a2 in itertools.product(range(N + 1), range(W), (UP, DOWN), (UP, DOWN)):
        s = prod(n, x, a1, a2)
        xs[s], ns[s] = x, n
        if n <= F:
            canP[s] = True
            if run_first and n >= 1:
                m1, m2 = flow(x, a1, a2, B, True)
                rewP[s], pen[s] = m2, late(x + m1 - m2)
                M += [(s, cln(D, n - m2 + P, x + m1 - m2, b1), T1[a1, b1]) for b1 in (UP, DOWN)]
            else:
                pen[s] = late(x)
                pm_step(M, s, n + P, x + flow(x, a1, a2, B, False)[0], a1, D - 1)
        if n == 0:
            canC[s] = False
            continue
        m1, m2 = flow(x, a1, a2, B, True)
        rew[s] = m2
        n2 = n - 1 if clock else n - m2
        C += [(s, prod(n2, x + m1 - m2, b1, b2), T1[a1, b1] * T2[a2, b2]) for b1 in (UP, DOWN) for b2 in (UP, DOWN)]
    for r, n, x, a1 in itertools.product(range(1, D + rf), range(P - rf, N + 1), range(W), (UP, DOWN)):
        s = cln(r, n, x, a1)
        xs[s], ns[s] = x, n
        pm_step(C, s, n, x + flow(x, a1, UP, B, False)[0], a1, r - 1)
    mat = lambda t: sp.csr_matrix(([p for _, _, p in t], ([i for i, _, _ in t], [j for _, j, _ in t])), shape=(S, S))
    return dict(PC=mat(C), PM=mat(M), r=rew, rP=rewP, pen=pen, x=xs, n=ns, canC=canC, canP=canP, nprod=nprod,
                P=P, F=F, B=B, D=D, Q=Q, rf=rf)


def value_iteration(m, w=0.0):
    """Tijms' value iteration for the long-run average reward (the paper's Algorithm 1): stop when the bounds
    min and max of V_n - V_{n-1} are within EPS of each other (relative). Reward: lots plated - w x pen."""
    A = sp.vstack([m["PC"], m["PM"]]).tocsr()
    S, V = len(m["r"]), np.zeros(len(m["r"]))
    rP = m["rP"] - w * m["pen"]
    t0 = time.time()
    for it in range(1, 10**6):
        if it % 500 == 0 and time.time() - t0 > LIMIT_S:
            stop(f"value iteration did not converge within {LIMIT_S:g} s ({it} iterations)")
        Q = A @ V
        QC, QP = Q[:S] + m["r"], Q[S:] + rP
        clean = m["canP"] & (~m["canC"] | (QP > QC))
        Vn = np.where(clean, QP, QC)
        lo, hi = (Vn - V).min(), (Vn - V).max()
        V = Vn - Vn[0]
        if hi - lo <= EPS * lo:
            return clean, lo, hi, it
    stop("value iteration did not converge within 1000000 iterations")


def chain(m, clean, w=0.0):
    Pm = sp.diags((~clean).astype(float)) @ m["PC"] + sp.diags(clean.astype(float)) @ m["PM"]
    return Pm.tocsr(), m["r"] * ~clean + (m["rP"] - w * m["pen"]) * clean


def stationary(Pm):
    S = Pm.shape[0]
    A = sp.vstack([sp.csr_matrix(np.ones((1, S))), (Pm.T - sp.identity(S)).tocsr()[1:]]).tocsc()
    b = np.zeros(S)
    b[0] = 1.0
    return spl.spsolve(A, b)


def evaluate(m, clean):
    """Exact long-run figures of a policy from its stationary distribution (per step)."""
    Pm, r = chain(m, clean)
    pi = stationary(Pm)
    start = clean & m["canP"]                                   # a PM is chosen in this step
    during = (np.arange(len(r)) >= m["nprod"]) | (start & ((m["n"] == 0) | (m["rf"] == 0)))
    w = lambda mask, v: (pi[mask] @ v[mask]) / pi[mask].sum()
    return dict(th=pi @ r, pen=pi @ (m["pen"] * start), buf=pi @ m["x"], start=w(start, m["x"]),
                during=w(during, m["x"]), n_at=w(start, m["n"]), pms=pi[start].sum(),
                at_limit=pi[start & (m["n"] == 0)].sum() / pi[start].sum(), pi=pi)


def policy_iteration(m, clean, w=0.0):
    """Howard's policy iteration (second method): solve g + h = r + P h with h[0] = 0, improve, repeat."""
    S = len(m["r"])
    rP = m["rP"] - w * m["pen"]
    for it in range(1, 100):
        Pm, r = chain(m, clean, w)
        A = sp.hstack([sp.csc_matrix(np.ones((S, 1))), (sp.identity(S) - Pm).tocsc()[:, 1:]]).tocsc()
        z = spl.spsolve(A, r)
        g, h = z[0], np.concatenate([[0.0], z[1:]])
        QC, QP = m["r"] + m["PC"] @ h, rP + m["PM"] @ h
        new = np.where(QP > QC + 1e-9, True, np.where(QC > QP + 1e-9, False, clean))
        new = m["canP"] & (~m["canC"] | new)
        if (new == clean).all():
            return clean, g, it
        clean = new
    stop("policy iteration did not settle within 99 iterations")


def lp_highs(m, w=0.0):
    """Third method: the LP of the average-reward MDP over state-action frequencies, solved by HiGHS."""
    S = len(m["r"])
    win = np.flatnonzero(m["canP"] & m["canC"])
    forced = ~m["canC"]
    C = (m["PC"] + sp.diags(forced.astype(float)) @ m["PM"]).tocsr()        # with the forced PM rows
    E = sp.csr_matrix((np.ones(len(win)), (win, np.arange(len(win)))), shape=(S, len(win)))
    A = sp.vstack([sp.hstack([sp.identity(S) - C.T, E - m["PM"][win].T]),
                   sp.csr_matrix(np.ones((1, S + len(win))))]).tocsc()
    rhs = np.zeros(S + 1)
    rhs[-1] = 1.0
    rP = m["rP"] - w * m["pen"]
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", LIMIT_S)        # HiGHS에는 메모리 한도 옵션이 없고, scipy의 희소 직접 풀이에도 두 한도가 없습니다
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = A.shape[1], A.shape[0]
    lp.col_cost_ = -np.concatenate([np.where(forced, rP, m["r"]), rP[win]])
    lp.col_lower_, lp.col_upper_ = np.zeros(A.shape[1]), np.full(A.shape[1], highspy.kHighsInf)
    lp.row_lower_, lp.row_upper_ = rhs, rhs
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_, lp.a_matrix_.index_, lp.a_matrix_.value_ = A.indptr, A.indices, A.data
    h.passModel(lp)
    h.run()
    if h.getModelStatus() != highspy.HighsModelStatus.kOptimal:
        stop(f"HiGHS did not reach an optimum (limit {LIMIT_S:g} s)")
    y = np.array(h.getSolution().col_value)
    return -h.getInfo().objective_function_value, win, y[win] > 1e-9, y[S:] > 1e-9


def rules(m):
    """The simple rules, as policies on the same states."""
    prod, n, x = np.arange(len(m["r"])) < m["nprod"], m["n"], m["x"]
    win = prod & (n <= m["F"])
    out = {"fixed": prod & (n == 0),                                      # PM exactly at the limit
           "empty": win & ((n == 0) | (x == 0))}                          # in the window, when the zone is empty
    if m["Q"] is not None:
        out["qtime"] = win & ((n == 0) | (x + m["D"] <= m["Q"]))          # in the window, when no lot would expire
    return out


def no_pm(B, T1, T2):
    """Output per step of the same two machines with no PM at all (the upper bound)."""
    W = B + 1
    idx = lambda x, a1, a2: (x * 2 + a1) * 2 + a2
    Pm, r = np.zeros((4 * W, 4 * W)), np.zeros(4 * W)
    for x, a1, a2 in itertools.product(range(W), (UP, DOWN), (UP, DOWN)):
        m1, m2 = flow(x, a1, a2, B, True)
        r[idx(x, a1, a2)] = m2
        for b1, b2 in itertools.product((UP, DOWN), (UP, DOWN)):
            Pm[idx(x, a1, a2), idx(x + m1 - m2, b1, b2)] += T1[a1, b1] * T2[a2, b2]
    return stationary(sp.csr_matrix(Pm)) @ r


def simulate(seg, clean, reps=400, length=20000, burn=2000, seed=15):
    """Monte Carlo of the pair (reading A) with its own step code, not the matrices. It follows every lot through
    the zone (first in, first out) and counts the lots that start plating more than Q steps after descum, by kind:
    0 the rest (they met a plating stop), 1 in the zone at a PM start with x + D <= Q, 2 in the zone when a PM
    started with x + D > Q (the bound says all of these expire), 3 entered the zone during a PM. Per step after
    the warm-up."""
    P, F, B, D, Q = seg["P"], seg["F"], seg["B"], seg["D"], seg["Q"]
    pu1, pd1, pu2, pd2 = seg["T1"][UP, DOWN], seg["T1"][DOWN, UP], seg["T2"][UP, DOWN], seg["T2"][DOWN, UP]
    table = clean[: (F + 1) * (B + 1) * 4].reshape(F + 1, B + 1, 2, 2)    # decision per (n, x, M1, M2) in the window
    rng = np.random.default_rng(seed)
    rows = np.arange(reps)
    x, a1, a2, rem, head = (np.zeros(reps, int) for _ in range(5))
    n = np.full(reps, P)
    ent, kind = np.zeros((reps, B), int), np.zeros((reps, B), int)        # entry step and kind of each zone slot
    made, proxy, pms = np.zeros(reps), np.zeros(reps), np.zeros(reps)
    expired, kept = np.zeros((reps, 4)), np.zeros(reps)                   # kept: kind-2 lots plated in time
    for t in range(burn + length):
        on = t >= burn
        u1, u2 = rng.random(reps), rng.random(reps)
        start = (rem == 0) & (n <= F) & table[np.minimum(n, F), x, a1, a2]
        late = start & (x + D > Q)
        for k in range(B):                                                # mark the lots in the zone at a PM start
            sel = start & (k < x)
            kind[rows[sel], (head[sel] + k) % B] = np.where(late[sel], 2, np.maximum(kind[rows[sel], (head[sel] + k) % B], 1))
        proxy += on * late * x
        pms += on * start
        rem, n = np.where(start, D, rem), np.where(start, n + P, n)
        busy = rem > 0
        m2 = ~busy & (a2 == UP) & ((x > 0) | (a1 == UP))
        m1 = (a1 == UP) & ((x < B) | m2)
        pop = m2 & (x > 0)
        wait = t - ent[rows, head]
        k_pop = kind[rows, head]
        for j in range(4):
            expired[:, j] += on * (pop & (wait > Q) & (k_pop == j))
        kept += on * (pop & (wait <= Q) & (k_pop == 2))
        head, x = np.where(pop, (head + 1) % B, head), x - pop
        push = m1 & ~(m2 & ~pop)                                          # not passed straight to plating
        pos = (head + x) % B
        ent[rows[push], pos[push]] = t
        kind[rows[push], pos[push]] = np.where(busy[push], 3, 0)
        x = x + push
        n = n - m2
        made += on * m2
        rem = np.where(busy, rem - 1, rem)
        a1 = np.where(a1 == UP, u1 < pu1, u1 >= pd1).astype(int)
        a2 = np.where(busy & (rem == 0), u2 < pu2, np.where(busy, a2, np.where(a2 == UP, u2 < pu2, u2 >= pd2))).astype(int)
    return dict(th=made / length, proxy=proxy / length, pms=pms / length, exp=expired / length, kept=kept.sum())


def ci(v):
    return v.mean(), 1.96 * v.std(ddof=1) / np.sqrt(len(v))


def runs(mask, lab):
    """One policy panel in words: for lots to the limit 1..F, the zone levels (lab) at which to start the PM."""
    def say(row):
        hit = np.flatnonzero(row)
        if hit.size == 0:
            return "never"
        if hit.size == len(row):
            return "always"
        if hit.size == hit.max() + 1:
            return f"zone <= {lab[hit.max()]}"
        return f"zone in {[int(lab[i]) for i in hit]}"
    words = [say(mask[n]) for n in range(mask.shape[0])]
    out, first = [], 0
    for n in range(1, len(words) + 1):
        if n == len(words) or words[n] != words[first]:
            out.append(f"{first + 1}~{n}: {words[first]}" if n > first + 1 else f"{n}: {words[first]}")
            first = n
    return "; ".join(out)


def show_policy(clean, P, F, B):
    c = clean[: (P + F + 1) * (B + 1) * 4].reshape(P + F + 1, B + 1, 2, 2)[1:F + 1]
    lab = list(range(B + 1))
    panels = (("U-U", c[:, :, UP, UP], 0), ("U-D", c[:, :B, UP, DOWN], 0), ("B-D (zone full)", c[:, B:, UP, DOWN], B),
              ("D-D", c[:, :, DOWN, DOWN], 0), ("D-U (zone > 0)", c[:, 1:, DOWN, UP], 1),
              ("D-S (zone 0)", c[:, :1, DOWN, UP], 0))
    print("policy (descum-plating), lots to the limit -> when to start the PM (zone in lots):")
    for name, mask, off in panels:
        print(f"  {name:16s} {runs(mask, lab[off:])}")


# ---- the paper's toy problem (method check) ----
def steps(key):
    Pk, Fk, bk, d = key
    return Pk * 1000 // UNIT, Fk * 1000 // UNIT, bk * 1000 // UNIT, d // 200


def instance(key, run_first=False):
    m = build(*steps(key), PAPER_T1, PAPER_T2, run_first=run_first)
    vi, lo, hi, iters = value_iteration(m)
    out = {"key": key, "S": len(m["r"]), "iters": iters, "lo": lo, "hi": hi, "vi": evaluate(m, vi), "clean": vi}
    pol, g_pi, pi_it = policy_iteration(m, rules(m)["fixed"])
    seen = (out["vi"]["pi"] > 1e-12) & m["canP"] & m["canC"]
    out.update(g_pi=g_pi, pi_iters=pi_it, differ=int((pol != vi)[seen].sum()), fixed=evaluate(m, rules(m)["fixed"]))
    for k in ("vi", "fixed"):
        out[k].pop("pi", None)
    return out


def pct(a, b):
    return 100 * (a / b - 1)


def table2(res):
    rel = lambda r, k: pct(r["vi"][k], r["fixed"][k])
    rows = np.array([(pct(r["vi"]["th"], r["fixed"]["th"]), rel(r, "buf"), rel(r, "start"), rel(r, "during"),
                      -100 * r["vi"]["n_at"] / steps(r["key"])[1]) for r in res])
    print(f"instances {len(res)} (paper: 863); example mean [smallest, largest] | paper Mean, Minimum row, Maximum row")
    for j, name in enumerate(COLS):
        print(f"  {name:14s} {rows[:, j].mean():8.3f} [{rows[:, j].min():8.3f}, {rows[:, j].max():8.3f}] | "
              f"{TABLE2['mean'][j]:8.3f} {TABLE2['min'][j]:8.3f} {TABLE2['max'][j]:8.3f}")
    print(f"  instances above 3.318 %: {(rows[:, 0] > 3.318).sum()}")


def pi_check(res):
    gap = np.array([abs(r["g_pi"] - r["vi"]["th"]) / r["g_pi"] for r in res])
    inside = sum(r["lo"] - 1e-12 <= r["g_pi"] <= r["hi"] + 1e-12 for r in res)
    print(f"PI optimum inside the VI bounds: {inside} of {len(res)}; max relative gap VI policy vs PI {gap.max():.1e}; "
          f"instances where PI and VI choose differently in a visited state: {sum(r['differ'] > 0 for r in res)}")

# %%
# 공통 키트를 읽고 검사한 뒤, descum -> 범프 도금 구간의 값을 단계(도금 lot 하나의 평균 시간) 단위로 바꿉니다
kit = check_kit.load(KIT_DIR / "line.json")
print("키트 검사에서 찾은 문제 수 =", len(check_kit.validate(kit)))
seg = segment(kit)
P, F, B, D, Q, day = seg["P"], seg["F"], seg["B"], seg["D"], seg["Q"], seg["per_day"]
T1, T2 = seg["T1"], seg["T2"]                  # descum, 도금의 단계별 전이확률(가동 -> 정지, 정지 -> 가동)
print(f"한 단계 = {seg['step']:g}분, 정비 주기 {P} lot, 앞당김 허용 {F} lot, 정비 {D}단계, 큐타임 {Q}단계, 구간 상한 {B} lot")
print(f"단계마다 끝날 확률: descum 가동 {T1[UP, DOWN]:.4f}, 정지 {T1[DOWN, UP]:.4f}; 도금 가동 {T2[UP, DOWN]:.4f}, 정지 {T2[DOWN, UP]:.4f}")
print(f"모델 안의 평균 가동 / 정지(시간): descum {1 / T1[UP, DOWN]:.1f} / {1 / T1[DOWN, UP]:.2f}, "
      f"도금 {1 / T2[UP, DOWN]:.1f} / {1 / T2[DOWN, UP]:.2f}")
print(f"늦은 정비 시작: 구간 + {D} > {Q}, 곧 구간 {Q - D + 1} lot 이상")

# 상태와 전이행렬을 만들고, W(다시 descum하는 lot 하나의 손실)별로 value iteration을 풉니다
m = build(P, F, B, D, T1, T2, Q=Q)
pol = {w: value_iteration(m, w) for w in (W_MAIN,) + W_ALT}
clean, lo, hi, iters = pol[W_MAIN]
print(f"상태 {len(m['r'])}개; value iteration(W = 1) {iters}번 반복, 최적 보상의 범위 [{lo:.6f}, {hi:.6f}]")

# 최적 정책: 한도까지 남은 lot 수별로, 구간에 몇 lot이 있을 때 도금을 세우는가
print("W = 1:")
show_policy(clean, P, F, B)
print("W = 5:")
show_policy(pol[5.0][0], P, F, B)

# %% [markdown]
# ## 결과
#
# **키트 구간의 해.** 상태는 2590개입니다. value iteration(W = 1)은 5894번 반복 후 멈췄고, 최적 보상(단계당 도금 lot - 늦은 lot)의 범위는 [0.847027, 0.847111]입니다.
#
# **언제 도금을 세우는가(W = 1, 최적 정책).** 표기는 "descum-도금"이며 U는 가동, D는 정지, B는 구간이 가득 차 descum이 막힘(6 lot), S는 도금이 받을 lot이 없음(구간 0, descum 정지)입니다. 한도까지 1~12 lot이 남은 여유 구간에서:
# - U-U(둘 다 가동): 하지 않습니다.
# - U-D(도금 고장, 구간 6 lot 미만): 항상 합니다.
# - B-D(구간 가득, 도금 고장): 항상 합니다.
# - D-D(둘 다 정지): 1 lot이 남으면 항상, 2~6 lot이면 구간이 0, 1, 2, 3, 4, 6 lot일 때(5 lot은 제외), 7~12 lot이면 구간 4 lot 이하일 때 합니다.
# - D-U(descum 정지, 구간에 lot 있음): 하지 않습니다. 도금이 구간을 비우게 둡니다.
# - D-S(descum 정지, 구간 0): 항상 합니다.
#
# 관리자의 말로 줄이면, 도금이 어차피 고장으로 섰을 때 그 자리에서 양극 교체를 붙여 하고, descum이 서서 구간이 빈 순간에도 합니다. 둘 다 돌 때는 한도까지 기다립니다. W = 1의 큐타임 항은 정책을 거의 바꾸지 않습니다(W = 0과 생산량 차이 0.001 lot/일 수준).
#
# **W = 5의 정책.** U-U에서 1 lot이 남으면 구간 4, 5, 6 lot일 때, 2~11 lot이 남으면 구간이 정확히 4 lot일 때 하고, 12 lot이면 하지 않습니다. B-D는 1~5 lot이 남았을 때만 하고 6~12 lot이면 하지 않습니다. D-D는 1 lot이면 구간 0, 1, 2, 3, 4, 6 lot일 때, 2~12 lot이면 4 lot 이하일 때 합니다. U-D와 D-S는 항상, D-U는 하지 않습니다. 구간 4 lot은 정비해도 늦은 lot이 생기지 않는 가장 높은 수준입니다(4 + 4 = 8). 정책이 왜 3 lot 이하에서는 기다리는지는 이 예제가 따로 설명하지 않습니다.

# %%
# 관리자용 비교: 규칙마다 정상 상태 확률로 하루 도금 lot, 늦은 lot, 정비 시작 때 구간, 한도에서 한 정비 비율을 정확히 계산합니다
mt = build(P, F, B, D, T1, T2, Q=Q, clock=True)            # 시간 기준 규칙용(매 단계 한도까지 남은 수를 줄임)
ev = {"time": evaluate(mt, rules(mt)["fixed"])}
ev.update({k: evaluate(m, c) for k, c in rules(m).items()})
ev.update({f"vi{w:g}": evaluate(m, pol[w][0]) for w in (0.0, W_MAIN, 5.0)})
names = (("time", "시간 기준(60시간마다)"), ("fixed", "한도에서 정비"), ("empty", "구간이 비었을 때"),
         ("qtime", "구간 4 lot 이하일 때"), ("vi0", "최적 정책 W = 0"), ("vi1", "최적 정책 W = 1"), ("vi5", "최적 정책 W = 5"))
base = ev["fixed"]["th"]
for k, txt in names:
    e = ev[k]
    print(f"{txt}: {day * e['th']:.3f} lot/일 ({pct(e['th'], base):+.3f} %), 늦은 lot {day * e['pen']:.3f}/일, "
          f"정비 시작 때 구간 {e['start']:.3f} lot, 한도에서 한 정비 {100 * e['at_limit']:.1f} %")
print(f"정비 없음(상한): {day * no_pm(B, T1, T2):.3f} lot/일")

# %% [markdown]
# **관리자용 비교(정확한 장기 값, 하루 기준, 해석 A).** 하루 도금 lot, 한도에서 정비 대비 변화, 늦은 lot, 정비 시작 때 구간 평균, 한도에서 한 정비의 비율 순입니다.
# - 시간 기준(60시간마다): 20.881 lot, -0.146 %, 늦은 lot 1.065, 구간 3.815 lot, 100.0 %.
# - 한도에서 정비: 20.912 lot, 0 %, 0.952, 3.747 lot, 100.0 %.
# - 구간이 비었을 때: 20.943 lot, 0.151 %, 0.918, 3.582 lot, 81.0 %.
# - 구간 4 lot 이하일 때: 20.935 lot, 0.112 %, 0.806, 3.686 lot, 41.1 %.
# - 최적 정책 W = 0: 21.151 lot, 1.146 %, 0.822, 3.394 lot, 72.6 %.
# - 최적 정책 W = 1: 21.150 lot, 1.141 %, 0.820, 3.392 lot, 72.7 %.
# - 최적 정책 W = 5: 21.070 lot, 0.760 %, 0.798, 3.406 lot, 31.1 %.
# - 정비 없음(상한): 21.894 lot.
#
# 최적 정책(W = 1)은 한도에서 정비하는 것보다 하루 약 0.24 lot(1.141 %) 더 도금하고 늦은 lot을 0.952에서 0.820으로 줄입니다. 구간 상태를 보는 단순 규칙 둘은 0.112~0.151 %로 최적 정책이 얻는 몫의 10~13 %입니다. 큐타임 규칙은 늦은 lot이 0.806으로 최적 정책보다도 적지만 생산량은 거의 늘지 않습니다. W = 5는 늦은 lot을 0.798까지만 줄이면서 개선을 0.760 %로 낮춥니다. 정비 시점만으로 줄일 수 있는 늦은 lot은 많지 않습니다. 최적 정책(W = 1)에서도 정비의 72.7 %가 한도에서 일어나고, 그 순간의 구간 lot 수는 정책이 고를 수 없습니다.
#
# ## 직접 바꿔 보기
#
# 아래 셀은 W(다시 descum하는 lot 하나에 매기는 생산량 손실)와 구간 상한 `cap`을 바꿔 최적 정책을 다시 풉니다. 기본값 W = 1, `cap` = 6은 위 비교의 최적 정책 W = 1 값(21.150 lot, 1.141 %, 늦은 lot 0.820)을 다시 냅니다. W를 0이나 5로, `cap`을 5나 8로 바꿔 보세요. `cap`을 바꾸면 한도에서 정비하는 규칙도 같은 상한으로 다시 계산합니다.

# %%
W, cap = 1.0, 6                                   # 다시 descum하는 lot 하나의 손실(lot), 구간 상한(lot)
mm = m if cap == B else build(P, F, cap, D, T1, T2, Q=Q)
e_fix = evaluate(mm, rules(mm)["fixed"])
e_vi = evaluate(mm, value_iteration(mm, W)[0])
print(f"W = {W:g}, 구간 상한 {cap} lot: 한도에서 정비 {day * e_fix['th']:.3f} lot/일, "
      f"최적 정책 {day * e_vi['th']:.3f} lot/일 ({pct(e_vi['th'], e_fix['th']):+.3f} %), 늦은 lot {day * e_vi['pen']:.3f}/일")

# %%
# Monte Carlo: 행렬을 쓰지 않고 단계 규칙과 lot별 선입선출 대기열을 따로 구현했습니다(400회 x 20000단계, 앞 2000단계 제외).
# lot마다 descum 종료부터 도금 시작까지 센 대기가 8단계를 넘으면 다시 descum입니다.
mc = {}
for k, txt in (("fixed", "한도에서 정비"), ("qtime", "구간 4 lot 이하일 때"), ("vi1", "최적 정책 W = 1")):
    c = rules(m)[k] if k in rules(m) else pol[W_MAIN][0]
    s = simulate(seg, c)
    th, th_h = ci(s["th"])
    px, px_h = ci(s["proxy"])
    tot, tot_h = ci(s["exp"].sum(axis=1))
    e = ev[k]
    mc[k] = dict(th=th, th_h=th_h, px=px, px_h=px_h, s=s, c=c)
    print(f"{txt}: {day * th:.3f} +- {day * th_h:.3f} lot/일 (정확값 {day * e['th']:.3f}), "
          f"늦은 lot {day * px:.3f} +- {day * px_h:.3f} (정확값 {day * e['pen']:.3f})")
    print(f"  재-descum {day * tot:.3f} +- {day * tot_h:.3f} lot/일 = 늦은 정비 시작 {day * s['exp'][:, 2].mean():.3f} + "
          f"다른 정비 시작 {day * s['exp'][:, 1].mean():.3f} + 정비 중 들어옴 {day * s['exp'][:, 3].mean():.3f} + "
          f"도금 고장 {day * s['exp'][:, 0].mean():.3f}; 늦은 정비 시작 때 구간에 있다가 제시간에 도금한 lot {int(s['kept'])}개")

# 해석 B: 정비를 고른 단계는 평소대로 돌고 그 뒤 4단계 정비합니다(진행 중인 고장을 정비에 포함하지 않음)
mb = build(P, F, B, D, T1, T2, Q=Q, run_first=True)
eb, fb = evaluate(mb, value_iteration(mb, W_MAIN)[0]), evaluate(mb, rules(mb)["fixed"])
print(f"해석 B, W = 1: 한도에서 정비 {day * fb['th']:.3f} lot/일, 늦은 lot {day * fb['pen']:.3f}; "
      f"최적 정책 {day * eb['th']:.3f} lot/일 ({pct(eb['th'], fb['th']):+.3f} %), 늦은 lot {day * eb['pen']:.3f}")

# %% [markdown]
# **실제 재-descum(Monte Carlo, lot마다 대기 시간을 셈).** 하루 재-descum lot 수와 그 원인입니다. 원인은 늦은 정비 시작 때 구간에 있던 lot, 다른 정비 시작 때 구간에 있던 lot, 정비 중에 구간에 들어온 lot, 도금 고장을 만난 lot 순입니다.
# - 한도에서 정비: 1.876 lot = 0.953 + 0.041 + 0.068 + 0.814.
# - 구간 4 lot 이하일 때: 1.898 lot = 0.807 + 0.176 + 0.064 + 0.851.
# - 최적 정책 W = 1: 1.627 lot = 0.819 + 0.039 + 0.070 + 0.698.
#
# 최적 정책은 재-descum을 약 13 % 줄입니다(1.876에서 1.627). 큐타임 규칙은 늦은 lot은 줄이지만 전체는 오히려 조금 많습니다. 4 lot에서 시작한 정비는 대기를 정확히 8단계로 만들어 여유가 없고, 그 뒤 도금이 한 번만 더 서도 넘기 때문입니다(0.176). 재-descum의 43~45 %는 정비가 아니라 도금 고장을 만난 lot이며(0.814 / 1.876, 0.851 / 1.898, 0.698 / 1.627), 정비 시점으로는 일부만 줄어듭니다(0.814에서 0.698). 그 몫은 구간 상한이나 descum 투입 보류(카드 26의 질문)로 다룰 문제입니다.
#
# **해석 B(민감도, W = 1).** 한도에서 정비는 20.912 lot과 늦은 lot 0.952로 같고, 최적 정책은 21.060 lot(0.712 %)과 늦은 lot 0.836입니다. 개선의 약 38 %(1.141 %에서 0.712 %로 줄어든 몫)는 고장 수리를 정비에 포함할 수 있다는 해석 A의 가정에서 옵니다.

# %%
# 방법 재현: 같은 코드에 논문의 값(W = 0)을 넣고 표 1의 모든 조합 864개를 CPU 코어에 나눠 풉니다(해석 A와 B)
keys = list(itertools.product(GRID_K["P"], GRID_K["F"], GRID_K["b"], GRID_D))
with ProcessPoolExecutor(max_workers=os.cpu_count(), mp_context=multiprocessing.get_context("fork")) as ex:
    res = list(ex.map(instance, keys, chunksize=4))
    res_b = list(ex.map(partial(instance, run_first=True), keys, chunksize=4))
f6 = {r["key"]: r for r in res}[FIG6]
print(f"그림 6 사례: 상태 {f6['S']}개, {f6['iters']}번 반복, 범위 [{f6['lo']:.6f}, {f6['hi']:.6f}], "
      f"한도 정비 {f6['fixed']['th']:.6f}, 최적 {f6['vi']['th']:.6f}, 개선 {pct(f6['vi']['th'], f6['fixed']['th']):.3f} %")
table2(res)                                        # 각 값은 최적 정책이 한도 정비보다 몇 % 달라지는지, 오른쪽은 논문 표 2
imp_b = np.array([pct(r["vi"]["th"], r["fixed"]["th"]) for r in res_b])
print(f"해석 B: throughput 개선 평균 {imp_b.mean():.3f} [{imp_b.min():.3f}, {imp_b.max():.3f}]")

# %% [markdown]
# **방법 재현(논문의 축소 문제, W = 0, 논문의 숫자).** 같은 코드에 논문의 값(초당 20개, 한 단계 200초, 끝날 확률 0.26과 0.74, 0.15와 0.85, 표 1의 범위)을 넣으면 이전 초안과 같은 숫자가 나옵니다.
# - 그림 6 사례(P 200k, F 80k, b 40k, d 3000초): 상태 9592개, 18762번 반복, 범위 [0.680033, 0.680101], 한도 정비 0.669302, 최적 0.680067, 개선 1.608 %.
# - 표 2와 비교(해석 A, 864개, 논문은 863개): throughput 평균 1.661 % (0.045 ~ 3.812), 논문 평균 1.129, 최솟값 행 0.002, 최댓값 행 3.318. 평균 버퍼량 -5.222 % (-32.886 ~ 1.931), 논문 0.937, 5.701, -3.112. 정비 시작 때 버퍼량 -40.679 % (-77.337 ~ -8.976), 논문 -31.875, 2.620, -82.143. 정비 중 버퍼량 -18.527 % (-64.589 ~ -2.492), 논문 -7.928, 2.274, -37.238. 여유 구간 사용 -55.910 % (-82.839 ~ -41.413), 논문 -56.158, -23.065, -90.225. 논문 최댓값 3.318 %를 넘는 사례가 7개입니다.
# - 해석 B의 throughput 개선은 평균 0.778 % (0.015 ~ 2.117)입니다. 논문 평균 1.129 %는 두 해석 사이에 있습니다.
#
# **출처가 주장한 것, 재현한 것, 더한 것.**
# - 출처의 주장: 논문은 축소 문제 863개에서 평균 1.13 %, 최대 3.32 % 개선과, P와 F의 차이가 작고 버퍼가 작을수록 개선이 크다는 경향을 적었습니다. 특허 US 8,609,526은 descum 뒤 큐타임이 짧고(12시간보다 짧기도 함) 넘기면 다시 descum해야 한다고, US 6,647,307은 safety WIP로 큐타임 구간의 투입을 막는 방법을 적었습니다.
# - 재현한 것: 논문 축소 문제의 개선 부호와 크기 범위, 정비 시작 때와 정비 중 버퍼량이 줄어드는 방향(이전 초안의 표 2 비교 그대로). 평균 1.129 %와 평균 버퍼량 증가는 재현하지 못했습니다.
# - 이 예제가 더한 것: 범핑 라인 무대(공통 키트), 상태를 늘리지 않는 큐타임 항과 그것이 하한이라는 증명, lot마다 대기 시간을 세는 Monte Carlo와 재-descum 원인 분해, 단순 규칙 비교, W와 해석 B 민감도.
#
# **이 예제가 보이지 않는 것.** 실제 범핑 라인, 실제 고장 분포, descum의 실제 속도(여유 처리 능력), descum 투입 보류 규칙, 같은 설비의 도금액 교체, RDL 도금 구간(Q3)은 다루지 않습니다. 개선 폭과 재-descum 수는 합성 키트의 값이며 현장 효과를 뜻하지 않습니다.
#
# ## 검증
#
# - 손 계산: 끝날 확률 1 - e^(-1/40) = 0.02469, 1 - e^(-1/2) = 0.39347, 1 - e^(-1/50) = 0.01980, 1 - e^(-1/3) = 0.28347이 출력과 같습니다. 상태 수 (60 + 12 + 1) × 7 × 4 + (4 - 1) × 13 × 7 × 2 = 2044 + 546 = 2590개, 늦은 정비 시작은 x + 4 > 8이므로 구간 5 lot 이상, 키트의 범프 도금 가동률은 1173.6 / 1358.5 = 86.4 %입니다.
# - policy iteration(Howard, 같은 행렬, 다른 알고리즘): W = 1에서 0.847069로 value iteration 범위 [0.847027, 0.847111] 안이고 4번 반복, W = 0에서 0.881300으로 [0.881256, 0.881344] 안이고 3번, W = 5에서 0.711637로 [0.711601, 0.711672] 안이고 4번입니다. 세 경우 모두 방문하는 상태에서 다른 행동을 고르는 곳이 0개입니다. 논문 사례에서는 해석 A와 B 모두 864개 중 864개가 범위 안이고(상대 차이 최대 3.9e-15와 6.6e-15), 해석 B에서 127개 사례가 같은 값의 다른 행동을 고릅니다.
# - LP(HiGHS 1.16.0, 상태-행동 빈도 LP, 큐타임 항 포함): W = 1 0.847069, W = 0 0.881300, W = 5 0.711637로 value iteration, policy iteration과 같습니다. 세 경우 모두 LP가 쓰는 여유 구간 상태 336개에서 value iteration과 같은 행동입니다.
# - Monte Carlo(행렬을 쓰지 않고 단계 규칙과 lot별 선입선출 대기열을 따로 구현, 400회 × 20000단계, 앞 2000단계 제외, seed 15, 세 정책에 같은 난수). 하루 도금 lot과 늦은 lot, ±는 95 % 구간입니다.
#   - 한도에서 정비: 20.915 ± 0.009(정확값 20.912), 0.953 ± 0.006(0.952), 재-descum 1.876 ± 0.011.
#   - 구간 4 lot 이하일 때: 20.939 ± 0.009(20.935), 0.807 ± 0.006(0.806), 재-descum 1.898 ± 0.011.
#   - 최적 정책 W = 1: 21.153 ± 0.008(21.150), 0.819 ± 0.006(0.820), 재-descum 1.627 ± 0.011.
#   - 모든 정확값이 구간 안에 있습니다. 늦은 정비 시작 때 구간에 있던 lot 가운데 제시간에 도금한 lot은 세 정책 모두 0개로, 하한의 논리가 모든 경로에서 맞습니다.
# - 논문 수치: 4절의 방법 재현 항목이 이 비교입니다. 일반화한 코드(설비 행렬을 인수로 받고 큐타임 항이 0)가 이전 초안의 숫자를 그대로 냅니다. 자세한 표는 `examples/25-plating-maintenance-qtime/VERIFY.md`에 있습니다.

# %%
# policy iteration(다른 알고리즘, 같은 행렬)과 HiGHS LP(상태-행동 빈도 LP)를 W = 1, 0, 5에서 value iteration과 비교합니다
dchk = {}
for w in (W_MAIN,) + W_ALT:
    c, lo_w, hi_w, _ = pol[w]
    p_pi, g_pi, it = policy_iteration(m, rules(m)["fixed"], w)
    e = evaluate(m, c)
    g_lp, win, used_c, used_p = lp_highs(m, w)
    seen = (e["pi"] > 1e-12) & m["canP"] & m["canC"]
    same = (c[win] & used_p & ~used_c).sum() + (~c[win] & used_c & ~used_p).sum()
    dchk[w] = dict(p_pi=p_pi, g_pi=g_pi, g_lp=g_lp, same=same, used_c=used_c, used_p=used_p, e=e, seen=seen)
    print(f"W = {w:g}: value iteration {e['th'] - w * e['pen']:.6f} (범위 [{lo_w:.6f}, {hi_w:.6f}]), "
          f"policy iteration {g_pi:.6f} ({it}번, 다른 행동 {int((p_pi != c)[seen].sum())}곳), "
          f"LP {g_lp:.6f} (여유 구간 상태 {(used_c | used_p).sum()}개 중 같은 행동 {same}개)")
# 논문 사례 864개(해석 A, B)에서 policy iteration의 최적값이 value iteration의 범위 안에 드는지
pi_check(res)
pi_check(res_b)

# %% [markdown]
# 아래 셀은 위 비교와 추가 확인(키트 검사, 손으로 센 상태 수와 끝날 확률, 전이행렬의 행 합, 정상 분포의 조건, 최적 정책이 단순 규칙보다 못하지 않다는 것, Monte Carlo의 구간과 씨앗 재현, 논문 사례 864개 전체)을 `PASS`/`FAIL` 한 줄씩으로 찍습니다. 숫자 검사는 허용오차나 규칙을 줄에 적고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다. value iteration의 종료 규칙은 상한과 하한의 차이가 하한의 0.0001배(0.01 %) 이하입니다.

# %%
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

WS = (W_MAIN,) + W_ALT
check("kit: check_kit.validate finds no problem (exact)", len(check_kit.validate(kit)) == 0)
hand_p = [1 - math.exp(-1 / 40), 1 - math.exp(-1 / 2), 1 - math.exp(-1 / 50), 1 - math.exp(-1 / 3)]
got_p = [T1[UP, DOWN], T1[DOWN, UP], T2[UP, DOWN], T2[DOWN, UP]]
check("end probabilities = 1 - exp(-1/mean) by hand for descum 40 h and 2 h, plating 50 h and 3 h (tol 1e-12)",
      max(abs(a - b) for a, b in zip(got_p, hand_p)) <= 1e-12)
check("state count = (60 + 12 + 1) x 7 x 4 + (4 - 1) x 13 x 7 x 2 = 2590 (exact)", len(m["r"]) == (P + F + 1) * (B + 1) * 4 + (D - 1) * (F + 1) * (B + 1) * 2 == 2590)

def stochastic(mm):
    sc = np.asarray(mm["PC"].sum(axis=1)).ravel(); sm = np.asarray(mm["PM"].sum(axis=1)).ravel()
    return bool(np.all(np.abs(sc[mm["canC"]] - 1) <= 1e-12) and np.all(np.abs(sm[mm["canP"]] - 1) <= 1e-12)
                and mm["PC"].min() >= 0 and mm["PM"].min() >= 0)
check("transition rows sum to 1 and have no negative entry, models A, clock and B (tol 1e-12)", all(stochastic(x) for x in (m, mt, mb)))
check(f"value iteration stopped inside its tolerance: hi - lo <= {EPS:g} x lo, W = 1, 0, 5 (rule)",
      all(pol[w][2] - pol[w][1] <= EPS * pol[w][1] for w in WS))
again = value_iteration(m, W_MAIN)
check("value iteration repeated gives the same policy and bounds (exact)", bool((again[0] == pol[W_MAIN][0]).all() and again[1:3] == pol[W_MAIN][1:3]))
check("policy iteration optimum inside the value iteration bounds, W = 1, 0, 5 (tol 1e-12)",
      all(pol[w][1] - 1e-12 <= dchk[w]["g_pi"] <= pol[w][2] + 1e-12 for w in WS))
check("policy iteration and value iteration choose the same action in every visited state, W = 1, 0, 5 (exact)",
      all(int((dchk[w]["p_pi"] != pol[w][0])[dchk[w]["seen"]].sum()) == 0 for w in WS))
check("reward of the value iteration policy = policy iteration optimum, W = 1, 0, 5 (tol 1e-9)",
      all(abs(dchk[w]["e"]["th"] - w * dchk[w]["e"]["pen"] - dchk[w]["g_pi"]) <= 1e-9 * dchk[w]["g_pi"] for w in WS))
check("HiGHS LP optimum = policy iteration optimum, W = 1, 0, 5 (tol 1e-9)",
      all(abs(dchk[w]["g_lp"] - dchk[w]["g_pi"]) <= 1e-9 * dchk[w]["g_pi"] for w in WS))
check("HiGHS LP uses the same action as value iteration in every window state it uses, W = 1, 0, 5 (exact)",
      all(dchk[w]["same"] == (dchk[w]["used_c"] | dchk[w]["used_p"]).sum() for w in WS))

def stationary_ok(w):
    c = pol[w][0]; Pm, _ = chain(m, c); pi = dchk[w]["e"]["pi"]
    return bool(abs(pi.sum() - 1) <= 1e-9 and pi.min() >= -1e-12 and np.abs(Pm.T @ pi - pi).max() <= 1e-9)
check("stationary distribution of each optimal policy: sums to 1, no negative entry, pi P = pi, W = 1, 0, 5 (tol 1e-9)",
      all(stationary_ok(w) for w in WS))
val = lambda e, w: e["th"] - w * e["pen"]
others = ("fixed", "empty", "qtime", "vi0", "vi1", "vi5")
check("each optimal policy earns at least the reward of every simple rule and of the other optima, in its own W (tol 1e-9)",
      all(val(ev[k], w) <= val(ev[f"vi{w:g}"], w) + 1e-9 for w in WS for k in others if k != f"vi{w:g}"))

check("Monte Carlo (own step code) inside its 95 % interval around the exact value: plated lots and late lots, three rules",
      all(abs(mc[k]["th"] - ev[k]["th"]) <= mc[k]["th_h"] and abs(mc[k]["px"] - ev[k]["pen"]) <= mc[k]["px_h"] for k in mc))
check("Monte Carlo: no lot that was in the zone at a late PM start was plated in time, three rules (exact)",
      all(int(mc[k]["s"]["kept"]) == 0 for k in mc))
small = lambda: simulate(seg, mc["fixed"]["c"], reps=20, length=500, burn=50)
a1_, a2_ = small(), small()
check("Monte Carlo reproducible: same seed gives the same run (exact)", bool(np.array_equal(a1_["th"], a2_["th"]) and np.array_equal(a1_["exp"], a2_["exp"])))

hand_S = lambda r: (steps(r["key"])[0] + steps(r["key"])[1] + 1) * (steps(r["key"])[2] + 1) * 4 \
    + (steps(r["key"])[3] - 1) * (steps(r["key"])[1] + 1) * (steps(r["key"])[2] + 1) * 2
check("paper grid: 864 instances per reading; Figure 6 instance has 9592 states by hand count (exact)",
      len(res) == len(res_b) == 864 and f6["S"] == hand_S(f6) == 9592)
check(f"paper grid: value iteration stopped inside its tolerance in every instance, both readings (rule hi - lo <= {EPS:g} x lo)",
      all(r["hi"] - r["lo"] <= EPS * r["lo"] for r in res + res_b))
check("paper grid: policy iteration optimum inside the value iteration bounds in every instance, both readings (tol 1e-12)",
      all(r["lo"] - 1e-12 <= r["g_pi"] <= r["hi"] + 1e-12 for r in res + res_b))
check("paper grid: relative gap between the value iteration policy and the policy iteration optimum, both readings (tol 1e-9)",
      all(abs(r["g_pi"] - r["vi"]["th"]) / r["g_pi"] <= 1e-9 for r in res + res_b))
check("paper grid, reading A: policy iteration and value iteration choose the same action in every visited state, 864 instances (exact)",
      all(r["differ"] == 0 for r in res))

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 세 방법(value iteration, policy iteration, HiGHS의 LP)이 같은 최적값을 내고, 정상 분포와 단순 규칙과의 비교, Monte Carlo가 모두 맞으므로 위 표의 숫자는 풀이 방법의 차이가 아니라 가정한 키트와 보상의 결과입니다. 논문 사례 864개에서도 policy iteration과 value iteration이 어긋나지 않았습니다. 이 결과가 말해 주는 것은 키트의 가정 안에서 정비 시점을 상태에 따라 고르면 한도에서 정비하는 것보다 하루 약 0.24 lot을 더 도금한다는 것까지이며, 실제 라인의 효과는 아닙니다.

# %% [markdown]
# ## 한계
#
# - 키트의 모든 숫자(설비 대수, 공정 시간, MTBF와 MTTR, PM 주기와 시간, 큐타임 8시간, 구간 상한의 2 lot 여유, W)는 가정입니다. 실제 라인이나 회사 데이터와 대조하지 않았습니다. 특허는 규칙과 결과만 뒷받침하고 숫자는 주지 않습니다.
# - 두 설비의 속도가 같다고 둡니다(논문: "The machine speed is constant and equal for both machines."). 키트의 descum은 lot당 30분이고 가동률 57.0 %로 여유가 있습니다. descum이 더 빠르면 구간이 더 빨리 다시 차므로 생산량 개선은 줄고 정비 시작 때 구간은 더 찰 것으로 보이지만 시험하지 않았습니다.
# - 막힌 descum의 생산은 잃는 것으로 셉니다. 실제로는 lot이 descum 앞에서 기다렸다가 나중에 들어가므로 생산량보다 대기 시간으로 나타납니다.
# - 해석 A는 도금 고장 수리를 4시간 정비 안에 함께 한다고 봅니다. 이 가정이 없는 해석 B에서 개선은 0.712 %입니다.
# - 지수분포와 60분 단계를 씁니다. 그래서 모델 안의 평균 정지 시간이 descum 2.54시간, 도금 3.53시간으로 키트 값(2시간, 3시간)보다 깁니다. 공정 시간의 변동(cv 0.1)과 제품별 도금 시간(66분, 54분)은 단계 하나로 합쳤습니다.
# - 큐타임 항은 정비 시작 때 구간에 있던 lot만 세는 하한입니다. W = 1, 5는 가정이며 W = 5의 정책은 Monte Carlo로 돌리지 않았습니다.
# - 다시 descum하는 lot은 descum을 다시 쓰지 않습니다. MDP에서는 보상에서 W만큼 빼고, Monte Carlo에서는 세기만 하고 그대로 도금합니다. 재작업이 descum과 구간에 주는 추가 부하는 없습니다.
# - 일찍 정비해도 다음 예정 시점이 그대로라는 논문의 규칙을 따릅니다. 정비할 때마다 매수를 새로 센다면 일찍 한 만큼 정비 횟수가 늘지만 다루지 않았습니다.
# - descum 투입을 미리 멈추는 행동(보류)은 이 MDP의 행동에 없습니다. 같은 설비의 도금액 교체(15000장마다 720분), descum의 chamber clean, RDL 도금 구간은 모델에 없습니다.
# - 방법 재현 부분: 논문은 축소 문제의 단계 순서, 정비 시작 단계의 처리, d의 단위, 확률의 정확한 뜻, 빠진 사례 하나, Monte Carlo의 길이와 반복 수를 적지 않았습니다. 이 예제가 정했으므로 표 2를 정확히 재현했다고 주장하지 않습니다. 알고리즘 1은 Tijms의 표준 형태(최대화, M_n - m_n ≤ ε m_n이면 멈춤)로 읽었습니다. 표 2의 Minimum과 Maximum 행은 열마다 정렬되어 있지 않아 범위로만 비교했습니다. 이전 초안의 그림 6a 정책 모양 비교와 그림 5 전이 확인은 이 편에서 다시 보이지 않습니다.
# - 강화학습(논문의 differential Q-learning)과 논문의 실제 라인 결과(표 3)는 만들지 않았습니다.
# - 회사 제품이나 데이터로 시험한 결과가 아닙니다.
#
# ## 교육자료
#
# **방법의 출처(무대가 아님).**
# - 논문: Geurtsen, M., Adan, I. J. B. F., & Atan, Z. (2023). Dynamic Scheduling of Maintenance by a Reinforcement Learning Approach: A Semiconductor Simulation Study. In B. Feng, G. Pedrielli, Y. Peng, S. Shashaani, E. Song, C. G. Corlu, L. H. Lee, E. P. Chew, T. Roeder, & P. Lendermann (Eds.), Proceedings of the 2022 Winter Simulation Conference: Reimagine Tomorrow (pp. 3110-3121). Article 10015402. Institute of Electrical and Electronics Engineers. 저장소 표지의 형식이며, 표지에 "Published: 23/01/2023"으로 적혀 있어 연도가 2023입니다. 학회는 2022년입니다.
# - DOI: https://doi.org/10.1109/WSC57314.2022.10015402 . 공개 사본: https://pure.tue.nl/ws/files/268931701/pdf.pdf (TU/e 저장소, 출판사 최종본, 2026-12-11 다시 내려받아 읽음).
# - 라이선스: 표지에 "Document license: TAVERNE". 이용 조건: "Users may download and print one copy of any publication from the public portal for the purpose of private study or research.", "You may not further distribute the material or use it for any profit-making activity or commercial gain", "You may freely distribute the URL identifying the publication in the public portal." PDF는 저장소에 넣지 않고 링크로만 인용합니다.
# - 가르치는 부분: 2절(유연 구간이 있는 수량 기준 정비, 그림 4), 3.1절(설비 2대와 버퍼 1개의 MDP), 3.2절(장기 평균 보상용 value iteration, 알고리즘 1), 4.1절(축소 문제, 표 1, 표 2). 논문의 무대는 다이 본드, 와이어 본드, 몰드 라인이며 이 편은 그 무대를 쓰지 않습니다.
# - 정확한 인용:
#   - 3110쪽 초록: "A Markov Decision Process is formulated for the problem and solved using Value Iteration and Reinforcement Learning Algorithms."
#   - 3110쪽: "The assembly process involves three steps in series: (1) die-bonding, (2) wire-bonding and (3) molding."
#   - 3113쪽: "The duration of up times and down times of the machine are derived from historical data and follow an exponential distribution."
#   - 3113쪽: "The cleaning duration is assumed to be deterministic."
#   - 3113쪽: "For this last policy, it is assumed that in the long-run, on average the exact same number of cleaning activities are performed as in the second policy."
#   - 3114쪽: "The machine speed is constant and equal for both machines."
#   - 3117쪽: "The speed of the machines is set to 20 products per second and a time step of 200 seconds is chosen."
#   - 3117쪽: "As exponential up and down times are assumed, the probability of ending an up or down state for a time step of 200 seconds can be determined for each machine type using the historical data."
#   - 3117쪽: "These are 0.26 (up), 0.74 (down) and 0.15 (up), 0.85 (down) for the first and the second machine respectively."
#   - 3117쪽: "The tolerance in the VI algorithm described in Algorithm 1 is set to 0.01%."
#   - 3117쪽: "A total of 863 unique instances are created, formed by combining the values in the ranges of parameters shown in Table 1."
#   - 3118쪽: "An average improvement of 1.13% is achieved with a smart policy derived from VI, where improvements up to 3.32% can be realized in some cases."
#   - 3118쪽: "Improvements are highest for the problem instances where the difference between the period P and flexibility window F is small and the buffer capacity b is small. The maintenance duration d does not seem to have a large effect."
# - 표 2의 숫자(3118쪽): Throughput Minimum 0.002, Mean 1.129, Maximum 3.318; Buffer 5.701, 0.937, -3.112; Buffer start 2.620, -31.875, -82.143; Buffer during 2.274, -7.928, -37.238; Window -23.065, -56.158, -90.225.
#
# **무대의 출처(공통 키트, `kits/bumping-line/README.md`에 인용 전문).** 2026-12-11에 Google Patents 본문을 열어 읽었습니다. 공개 특허 문서이며 재사용 조건은 확인하지 않았고, 문장 인용과 링크만 씁니다.
# - US 8,609,526 B2, "Preventing UBM oxidation in bump formation processes"(TSMC, 2013-12-17 공개), 문단 [0006]: "It was observed that the queue time (Q-time) after the descum step was often very short, sometime shorter than 12 hours, wherein the Q-time is the time that the respective wafer can be stored without incurring significant degradation before the copper plating is performed." 그리고 "If the Q-time expires before the copper plating has been performed, the respective wafer has to be re-descumed to re-clean the surface of the wafer." https://patents.google.com/patent/US8609526B2/en
# - US 6,647,307 B1, "Method for controlling queue time constraints in a fabrication facility"(TSMC, 2003-11-11 공개), Detailed Description: "In this approach, new wafers are not introduced to the relevant portion of the system if they will cause the WIP to exceed the safety WIP level." 식 (1): "SW(a1, a2) = λ(a2) × QT(a1, a2)". 전공정 특허입니다. https://patents.google.com/patent/US6647307B1/en
# - US 6,471,845 B1(Novellus, IBM, 2002-10-29 공개), Detailed Description: "Conventional bath-replenishment systems are chiefly based on the amount of plating charge passed (e.g., in Ampere-hours) or on the number of workpieces processed." 도금 PM을 웨이퍼 수로 센 근거입니다. https://patents.google.com/patent/US6471845B1/en
# - 이 자료들은 키트의 숫자를 주지 않습니다. 큐타임 8시간, 구간 상한 6 lot, 정비 주기와 시간은 모두 가정입니다.
