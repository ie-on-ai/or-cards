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
# # 카드 19. 시뮬레이션과 최적화를 함께 쓰기 (버퍼 크기 선택)
#
# 이 노트북은 요약(`summaries/19.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 합성 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 앞 공정과 뒤 공정 사이에 중간 재공품을 쌓아 두는 자리가 있습니다. 작업 시간이 들쭉날쭉해서 뒤 공정이 일감이 없어 놀거나, 앞 공정이 자리가 꽉 차서 멈춥니다. 자리를 늘리면 출하량이 늘지만 재공품(WIP)도 늘고 공간이 듭니다. 결정할 것은 목표 출하량을 채우는 가장 작은 버퍼 크기입니다. 공식으로 풀 수 없는 라인은 시뮬레이션으로 후보를 하나씩 재 보게 되는데, 시뮬레이션 결과에는 우연에 따른 흔들림이 있어서 한 번 잰 값만 믿으면 판단이 갈릴 수 있습니다.

# %% [markdown]
# ## 모델
# 예제의 데이터는 모두 합성 데이터입니다.
# - 설비 두 대가 직렬로 놓여 있고, 그 사이에 버퍼가 있습니다. 첫 설비는 원자재가 항상 있고, 작업을 마친 뒤 버퍼가 가득 차 있으면 그 자리에서 막힙니다(blocking). 둘째 설비는 버퍼에 일감이 있어야 일하고, 뒤쪽은 막히지 않습니다.
# - 작업 시간은 지수분포이며 평균은 첫 설비 0.9, 둘째 설비 1.0 시간 단위입니다.
# - 결정 변수: 버퍼 크기 B (작업 수). 후보는 1부터 8까지입니다.
# - 제약: 단위 시간당 완료 작업 수(throughput)가 목표 0.90 이상이어야 합니다.
# - 목적: 제약을 만족하는 가장 작은 B.
# - OR 분류: 시뮬레이션 기반 최적화(simulation optimization). 이산 사건 시뮬레이션(discrete-event simulation)으로 후보를 평가하고, 후보를 하나씩 비교해 고릅니다.
# - 시뮬레이션 설정: 후보마다 30번 반복, 반복당 5000 시간 단위, 처음 500 시간 단위는 워밍업으로 버립니다.
#
# ### 입력 자료
# | 항목 | 값 | 단위 |
# |---|---:|---|
# | 첫 설비의 평균 작업 시간 $m_1$ | 0.9 | 시간 단위 |
# | 둘째 설비의 평균 작업 시간 $m_2$ | 1.0 | 시간 단위 |
# | 목표 throughput $\theta^{\mathrm{target}}$ | 0.90 | 작업/시간 단위 |
# | 후보 버퍼 크기 $B$ | 1, 2, ..., 8 | 작업 수 |
# | 반복 수 $R$ / 반복당 길이 $H$ / 워밍업 $W$ | 30 / 5000 / 500 | 회 / 시간 단위 / 시간 단위 |
#
# ### 수식
# 이 카드는 시뮬레이션으로 후보를 평가하는 최적화입니다. 수식은 선택 문제, 시뮬레이션이 구현하는 라인의 논리, 비교에 쓰는 정확해입니다.
#
# $$
# \begin{aligned}
# \min_{B \in \{1, \dots, 8\}} \; & B && \text{(smallest buffer)} \\
# \text{s.t.} \quad & \theta(B) \ge \theta^{\mathrm{target}} && \text{(throughput target)} \\
# S_1 \sim \mathrm{Exp}(m_1), \quad S_2 & \sim \mathrm{Exp}(m_2) && \text{(service times)} \\
# \text{machine 1: } & \text{after } S_1 \text{ put one job into the buffer; wait while it holds } B \text{ jobs} && \text{(blocking)} \\
# \text{machine 2: } & \text{take one job; after } S_2 \text{ count a completion} && \text{(starving if empty)} \\
# \hat\theta_r(B) &= \frac{\#\{\text{completions in } (W, H]\}}{H - W} && \forall\, r = 1, \dots, R \quad \text{(one run)} \\
# \bar\theta(B) \pm t_{0.975,\,R-1}\, \frac{s}{\sqrt{R}} & && \text{(mean and 95 \% interval over runs)} \\
# \pi_k &= \frac{\rho^{k}}{\sum_{j=0}^{B+2} \rho^{j}}, \quad \rho = \frac{m_2}{m_1} && \forall\, k = 0, \dots, B + 2 \quad \text{(exact: birth-death chain)} \\
# \theta(B) &= \frac{1}{m_2} \left( 1 - \pi_0 \right) && \text{(exact throughput)}
# \end{aligned}
# $$
#
# 여기서
# - $B$는 결정 변수인 버퍼 크기(작업 수), $S_1, S_2$는 지수분포를 따르는 작업 시간(평균 $m_1, m_2$), $\theta(B)$는 단위 시간당 완료 작업 수의 장기 평균입니다.
# - $\hat\theta_r(B)$는 반복 $r$에서 워밍업 $W$ 뒤에 둘째 설비가 끝낸 작업 수를 $H - W$로 나눈 값입니다. 반복 $R = 30$회의 평균 $\bar\theta$와 95% 구간 반폭이 시뮬레이션 추정입니다.
# - 정확해에서 상태 $k$는 "버퍼에 있는 작업, 둘째 설비 안의 작업, 첫 설비에서 막힌 작업"의 합이며 $B + 3$개 상태($0$부터 $B + 2$)입니다. $\pi_k$는 정상 상태에서 상태 $k$에 있을 확률입니다. 정확해는 작업 시간이 지수분포일 때만 성립합니다.
# - 아래 코드의 `M1`, `M2`, `TARGET`, `B`가 $m_1, m_2, \theta^{\mathrm{target}}, B$이고, `throughput()`이 $\hat\theta_r$, `estimate()`가 평균과 구간, `exact()`가 $\theta(B)$를 구현합니다. 선택 규칙은 아래 `chosen`입니다(추정 평균이 처음 목표 이상이 되는 가장 작은 $B$).
#
# 아래 셀이 라인의 시뮬레이션입니다. 버퍼는 SimPy의 `Store`이고, 첫 설비는 `buf.put`에서, 둘째 설비는 `buf.get`에서 기다립니다.

# %%
import sys
import simpy
import numpy as np

LAST = {}                           # 마지막 실행의 작업 수 계수(검증용)
M1, M2, TARGET = 0.9, 1.0, 0.90        # 첫 설비·둘째 설비의 평균 작업 시간(지수분포), 목표 throughput

def throughput(B, seed, horizon, warmup):
    rng = np.random.default_rng(seed); env = simpy.Environment()
    buf = simpy.Store(env, capacity=B)  # 두 설비 사이의 버퍼
    done = []                           # 둘째 설비의 작업 완료 시각
    cnt = {"puts": 0, "gets": 0}        # 버퍼에 넣은 작업 수, 꺼낸 작업 수
    def machine1():                     # 원자재는 항상 있음. 작업을 마친 뒤 버퍼가 가득이면 여기서 막힙니다
        while True:
            yield env.timeout(rng.exponential(M1))
            yield buf.put(1)
            cnt["puts"] += 1
    def machine2():                     # 일감이 있어야 일하고, 뒤쪽은 막히지 않음
        while True:
            yield buf.get()
            cnt["gets"] += 1
            yield env.timeout(rng.exponential(M2))
            done.append(env.now)
    env.process(machine1()); env.process(machine2()); env.run(until=horizon)
    LAST.update(puts=cnt["puts"], gets=cnt["gets"], in_buffer=len(buf.items), done=len(done))
    return sum(t > warmup for t in done) / (horizon - warmup)   # 워밍업 뒤 단위 시간당 완료 작업 수

# %% [markdown]
# 검증에 쓰는 정확해와, 후보 하나의 평균과 95% 구간을 내는 함수입니다. 정확해는 상태가 B+2개인 birth-death 연쇄로 풉니다.

# %%
def exact(B):                           # 버퍼 B칸 + 둘째 설비 안 1칸 + 첫 설비에서 막힌 1칸 = B+2칸
    rho, K = (1 / M1) / (1 / M2), B + 2
    pi = rho ** np.arange(K + 1); pi /= pi.sum()
    return (1 / M2) * (1 - pi[0])

def estimate(B, reps, horizon, warmup, seed0):
    x = np.array([throughput(B, seed0 + r, horizon, warmup) for r in range(reps)])
    return x.mean(), 2.045 * x.std(ddof=1) / np.sqrt(reps)     # 평균과 95% 구간 반폭

# %%
print(f"target throughput {TARGET}; machine means {M1}, {M2}   (30 replications x 5000 time units, warm-up 500)")
chosen = None; table = {}
for B in range(1, 9):
    m, hw = estimate(B, 30, 5000, 500, 1000 * B); table[B] = (m, hw)
    print(f"B={B}: simulated {m:.4f} +- {hw:.4f}   exact {exact(B):.4f}")
    if chosen is None and m >= TARGET: chosen = B       # 추정 평균이 처음 목표 이상이 되는 가장 작은 B
print("chosen B (smallest estimate >= target):", chosen)

# %% [markdown]
# ## 결과
# 목표 throughput은 0.90입니다. 후보별 시뮬레이션 평균(95% 구간)과 정확해(아래 검증 참조)는 다음과 같습니다.
# - B=1: 0.7869 ± 0.0038, 정확해 0.7880.
# - B=2: 0.8372 ± 0.0041, 정확해 0.8398.
# - B=3: 0.8743 ± 0.0035, 정확해 0.8740.
# - B=4: 0.8977 ± 0.0041, 정확해 0.8981.
# - B=5: 0.9176 ± 0.0045, 정확해 0.9160.
# - B=6: 0.9276 ± 0.0045, 정확해 0.9297.
# - B=7: 0.9443 ± 0.0043, 정확해 0.9405.
# - B=8: 0.9502 ± 0.0040, 정확해 0.9492.
#
# 추정 평균이 처음 0.90 이상이 되는 가장 작은 B는 5였습니다(0.9176 ± 0.0045). 첫 점검 때 B=4는 0.8977 ± 0.0041이었습니다. 구간이 목표 0.90을 포함하므로 후보로 남을 수 있는 값이었습니다. 그러나 정확해 0.8981은 목표보다 0.0019 낮습니다(0.90에서 0.8981을 뺀 값으로, 이 요약에서 계산했습니다). B=4는 목표에 0.0019 모자랐는데, 점검 구간은 목표를 걸치고 있었습니다. 시뮬레이션 평균 하나만 보고 고르면 시드에 따라 B=4가 뽑힐 수도 있었습니다. 이것이 이 편이 보여 주는 노이즈 교훈입니다.
#
# ## 직접 바꿔 보기
# 아래 셀은 후보 B 하나를 같은 설정으로 다시 시뮬레이션합니다. 기본값 B=5는 요약의 0.9176 ± 0.0045를 그대로 다시 냅니다. `B`를 1부터 8 사이에서 바꿔 보세요.

# %%
B = 5                                    # 버퍼 크기(1~8)
m, hw = estimate(B, 30, 5000, 500, 1000 * B)
print(f"B={B}: simulated {m:.4f} +- {hw:.4f}   exact {exact(B):.4f}")

# %% [markdown]
# 새 시드로 반복당 50000 시간 단위, 30번 반복한 긴 검증 실행은 다음과 같습니다.
# - B=5: 0.9163 ± 0.0010 (정확해 0.9160). 구간의 아래쪽 끝이 0.90보다 높아 목표를 달성합니다.
# - B=4: 0.8982 ± 0.0012 (정확해 0.8981). 목표에 약간 못 미칩니다.
#
# 선택은 B=5입니다.
#
# ## 검증
# 정확해를 독립 방법으로 썼습니다. 이 라인은 상태가 B+2개인 birth-death 연쇄로 풀립니다(버퍼 B칸, 둘째 설비 안의 한 칸, 첫 설비에서 막힌 한 칸). throughput은 1.0 × (1 − π0)이고, π0는 정상 상태에서 상태 0에 있을 확률입니다. B=1부터 8까지 모두 시뮬레이션 평균의 95% 구간 안에 정확해가 들어 있습니다. 가장 큰 차이는 B=7의 0.0038이며, 이때 구간 반폭은 0.0043입니다. 긴 실행에서도 B=5는 0.9163 대 0.9160, B=4는 0.8982 대 0.8981로 일치합니다.

# %%
# 선택한 B와 바로 아래 B를 새 시드, 10배 긴 실행으로 다시 잽니다
long_run = {}
for B in (chosen - 1, chosen):
    m, hw = estimate(B, 30, 50000, 1000, 900_000 + B * 100); long_run[B] = (m, hw)
    print(f"verify B={B}: {m:.4f} +- {hw:.4f}  -> {'reaches' if m - hw >= TARGET else 'does NOT clearly reach'} {TARGET}  (exact {exact(B):.4f})")

# %% [markdown]
# 아래 셀은 이 비교를 `PASS`/`FAIL` 한 줄씩으로 찍습니다. 정확해를 전이 방정식(global balance)으로 따로 풀어 닫힌 식과 맞춰 보고, 선택이 정확해 기준 가장 작은 B와 같은지, 작업 수가 보존되는지, 같은 씨앗이 같은 결과를 내는지도 확인합니다. 숫자 검사는 허용오차를 줄에 적고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.

# %%
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

def exact_generator(B):
    """Throughput from the global balance equations pi Q = 0, sum pi = 1 (second route to the exact value)."""
    K = B + 2; lam, mu = 1 / M1, 1 / M2
    G = np.zeros((K + 1, K + 1))
    for k in range(K):
        G[k, k + 1] += lam; G[k, k] -= lam           # a job arrives (machine 1 finishes into the system)
        G[k + 1, k] += mu; G[k + 1, k + 1] -= mu     # machine 2 finishes a job
    A = np.vstack([G.T, np.ones(K + 1)]); rhs = np.zeros(K + 2); rhs[-1] = 1
    pi = np.linalg.lstsq(A, rhs, rcond=None)[0]
    return mu * (1 - pi[0])

Bs = list(range(1, 9))
check("exact throughput by the closed form = global balance equations, B = 1 to 8 (tol 1e-12)",
      all(abs(exact(B) - exact_generator(B)) <= 1e-12 for B in Bs))
check("exact throughput never decreases when B grows, B = 1 to 8 (exact)", all(exact(B + 1) >= exact(B) for B in Bs[:-1]))
check("simulated throughput inside its 95 % interval around the exact value, B = 1 to 8", all(abs(m - exact(B)) <= hw for B, (m, hw) in table.items()))
smallest = next(B for B in Bs if exact(B) >= TARGET)
check("chosen B = smallest B whose exact throughput reaches the target (exact)", chosen == smallest)
(m5, h5), (m4, h4) = long_run[chosen], long_run[chosen - 1]
check("long run: lower end of the interval for the chosen B reaches the target", m5 - h5 >= TARGET)
check("long run: the B below the chosen one does not clearly reach the target", not (m4 - h4 >= TARGET))
check("long run: exact value inside the interval for both B", abs(m5 - exact(chosen)) <= h5 and abs(m4 - exact(chosen - 1)) <= h4)

def counts_ok(B):
    throughput(B, 12345, 2000, 200)
    return 0 <= LAST["puts"] - LAST["gets"] == LAST["in_buffer"] <= B and LAST["done"] <= LAST["gets"]
check("job counts: puts - gets = jobs left in the buffer, between 0 and B; completions <= gets, B = 1 to 8 (exact)", all(counts_ok(B) for B in Bs))
check("simulation reproducible: same seed gives the same throughput (exact)", throughput(5, 77, 2000, 200) == throughput(5, 77, 2000, 200))

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 시뮬레이션 추정이 여덟 후보 모두에서 정확해와 95% 구간 안에서 맞고, 정확해를 두 가지 방법으로 구해도 같으므로, B=5라는 선택은 시뮬레이션 잡음이 아니라 라인의 성질입니다. 첫 점검에서 가능해 보였던 B=4는 긴 실행에서 목표에 못 미친다는 것이 확인되었고, 정확해(0.8981)도 같은 결론입니다. 이 정확해는 지수분포 작업 시간에서만 쓸 수 있으므로, 실제 작업 시간 분포에서는 시뮬레이션이 판단의 근거가 됩니다.

# %% [markdown]
# ## 한계
# - 지수분포 작업 시간을 가정했습니다. 정확해가 이 가정에 의존하고, 실제 작업 시간 분포가 다르면 B의 답이 달라집니다.
# - 설비 두 대짜리 작은 라인입니다. 긴 라인에서 버퍼를 어디에 얼마나 놓을지는 다루지 않습니다.
# - 고장, 셋업, 여러 품목은 모형에 없습니다.
# - 처음 점검에서 후보를 고른 규칙은 평균이 목표를 넘는 가장 작은 B였습니다. 노이즈에 약한 규칙입니다. 보완책은 더 긴 최종 실행, 구간의 아래쪽 끝이 목표 이상일 것을 요구하는 규칙, 모든 B에 같은 난수열을 쓰는 방법(common random numbers)입니다. 이 예제는 앞의 두 가지만 썼고, common random numbers는 쓰지 않았습니다.
# - `Store`가 용량 0을 허용하지 않아 버퍼 없는 경우(B=0)는 평가하지 않았습니다.
# - 후보 8개를 전수 평가했습니다. 후보가 많거나 변수가 여럿이면 이 방식은 쓸 수 없고, 별도의 탐색 알고리즘이 필요합니다. 이 예제는 그 알고리즘을 보여 주지 않습니다.
# - 회사 제품이나 데이터로 시험한 결과가 아닙니다.
#
# ## 교육자료
# **주 자료 (버퍼):** MIT 2.854(F16) Introduction To Manufacturing Systems, "Single-Part-Type, Multiple Stage Systems"(OCW 자원명 `mit2_854f16_singlepart`), Stanley B. Gershwin, MIT.
# - URL: https://ocw.mit.edu/courses/2-854-introduction-to-manufacturing-systems-fall-2016/resources/mit2_854f16_singlepart/
# - 라이선스: CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/). 날짜는 페이지에 없고 슬라이드에 "Copyright c 2016 Stanley B. Gershwin"이 적혀 있습니다.
# - 가르치는 범위: 슬라이드 44-46 유한 버퍼 라인, 47-58 설비 두 대의 Markov 모형과 버퍼 크기에 따른 생산율, 59-64 목표 생산율을 채우는 가장 작은 버퍼 설계, 86-92 버퍼 공간 배분.
# - 정확한 인용:
#   - 44쪽: "Motivation for buffers: recapture some of the lost production rate."
#   - 46쪽: "No simple formula for calculating production rate or inventory levels."
# - 이 자료에는 코드와 시뮬레이션 기반 최적화 알고리즘이 없습니다. 비슷한 이름의 `multiplepart` 자료는 셋업과 로트 크기를 다루는 다른 자료입니다.
#
# **보조 자료 (노이즈):** "An Introduction to Simulation Optimization", Nanjing Jian, Shane G. Henderson, Cornell, Winter Simulation Conference 입문 튜토리얼, 2015-12-07.
# - URL: https://people.orie.cornell.edu/shane/pubs/WSC2015TutSlides.pdf
# - 라이선스: 명시되어 있지 않습니다. 링크로만 인용하고 아래 짧은 인용 외에는 옮기지 않습니다.
# - 가르치는 범위: 슬라이드 16-22 노이즈가 있는 목적함수의 최적화(17 노이즈, 18 실행 길이, 19 common random numbers, 21 최솟값 추정의 편향).
# - 정확한 인용:
#   - 17쪽: "Simulation Noise can Swamp the Signal"
#   - 21쪽: "the min of the estimates underestimates the true min:"
# - 이 예제에서 B=4가 점검 때 가능해 보였다가 긴 실행에서 탈락한 것이 이 내용에 해당합니다.
#
# 두 자료 모두 도구 튜토리얼이 아닌 강의 슬라이드입니다. SimPy 사용법은 공식 문서(https://simpy.readthedocs.io/en/latest/)를 따릅니다.
#
# ## 도구와 버전
# - SimPy 4.1.2, numpy 2.5.4, scipy 1.18.1 (Python 3.12.12). SimPy는 프로세스 기반 이산 사건 시뮬레이션 라이브러리이며 라이선스는 MIT입니다(작성 때의 검토 기준). numpy와 scipy는 BSD 계열로 알려져 있습니다(일반 지식이며 검증 때 확인하지 않았습니다). 검증한 4.1.2는 2026-05-24 릴리스이며 검증 시점의 최신입니다.
# - SimPy의 `Store`는 용량 0을 허용하지 않습니다. 그래서 예제는 B=1부터 시작합니다. 버퍼가 없는 라인은 다른 모형이 필요합니다.
# - 이 예제는 최적화 알고리즘 라이브러리를 쓰지 않고 후보 8개를 모두 평가합니다.
