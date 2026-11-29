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
# # 카드 21. 설비 유지보수와 교체 (Markov chain, renewal-reward)
#
# 이 노트북은 요약(`summaries/21.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 합성 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 설비는 쓸수록 마모되고 어느 날 갑자기 멈춥니다. 멈춘 뒤에 바꾸면 생산 손실과 긴급 수리비가 큽니다. 정해 둔 시점에 미리 바꾸면 비용은 적지만, 아직 쓸 수 있는 설비를 버리게 됩니다. 결정할 것은 고장 날 때까지 쓸지, 몇 주마다 교체할지입니다. 이 선택에 따라 주당 평균 비용이 달라집니다.

# %% [markdown]
# ## 모델
# 예제의 데이터는 모두 합성 데이터이며 교재 스타일로 가정한 값입니다.
# - 설비의 상태는 1(양호), 2(보통), 3(불량), 4(심각)의 네 단계이고, 마지막이 고장(F)입니다. 상태는 매주 한 번 바뀝니다. 마모는 앞으로만 진행합니다.
# - 주간 전이확률: 상태 1은 그대로 0.80, 상태 2로 0.15, 고장 0.05. 상태 2는 그대로 0.70, 상태 3으로 0.20, 고장 0.10. 상태 3은 그대로 0.65, 상태 4로 0.25, 고장 0.10. 상태 4는 그대로 0.60, 고장 0.40. 고장은 한 번 들어가면 나오지 않는 상태(absorbing state)로, 고장 나면 그 설비의 수명이 끝납니다.
# - 비용: 고장 후 교체 100, 계획 교체 20. 교체는 즉시 이루어지고 가동 중단 손실은 고장 비용 100에 들어 있다고 봅니다.
# - 결정: 고장까지 사용(run to failure)할지, 나이가 n주가 되면 교체할지(age-based). n을 1부터 40까지 비교합니다.
# - 목적: 장기 주당 평균 비용 최소화.
# - OR 분류: 확률 과정(Markov chain)과 renewal-reward 모델입니다. 장기 주당 비용은 한 주기의 기대 비용을 한 주기의 기대 길이로 나눈 값입니다.
#
# ### 입력 자료
# 주간 전이확률 $P_{ij}$ (행은 지금 상태, 열은 다음 주 상태)입니다. 고장 F는 한 번 들어가면 나오지 않는 상태(absorbing state)입니다.
#
# | 지금 → 다음 | 1 양호 | 2 보통 | 3 불량 | 4 심각 | F 고장 |
# |---|---:|---:|---:|---:|---:|
# | 1 양호 | 0.80 | 0.15 | 0 | 0 | 0.05 |
# | 2 보통 | 0 | 0.70 | 0.20 | 0 | 0.10 |
# | 3 불량 | 0 | 0 | 0.65 | 0.25 | 0.10 |
# | 4 심각 | 0 | 0 | 0 | 0.60 | 0.40 |
# | F 고장 | 0 | 0 | 0 | 0 | 1 |
#
# | 비용 | 값 (금액/회) |
# |---|---:|
# | 고장 후 교체 $C_f$ | 100 |
# | 계획 교체 $C_p$ | 20 |
#
# ### 수식
# 이 카드는 최적화 모델이 아니라 확률 과정이므로, 수식은 고장까지의 기대 시간을 정하는 연립방정식과 교체 정책의 주당 비용(renewal-reward)입니다.
#
# $$
# \begin{aligned}
# t_i &= 1 + \sum_{j=1}^{4} Q_{ij}\, t_j && \forall\, i = 1, \dots, 4 \quad \text{(expected weeks to failure)} \\
# a_k &= \mathbb{P}(L > k) = \sum_{i=1}^{4} \left( e_1^{\top} P^{k} \right)_i && \forall\, k \ge 0 \quad \text{(survival after } k \text{ weeks)} \\
# \rho_{\mathrm{RTF}} &= \frac{C_f}{t_1} && \text{(run to failure, cost per week)} \\
# \rho(n) &= \frac{C_p\, a_n + C_f\, (1 - a_n)}{\sum_{k=0}^{n-1} a_k} && \forall\, n = 1, \dots, 40 \quad \text{(replace at age } n \text{)} \\
# n^{*} &= \arg\min_{1 \le n \le 40} \rho(n) && \text{(best interval)}
# \end{aligned}
# $$
#
# 여기서
# - $Q$는 $P$에서 네 가동 상태만 떼어 낸 $4 \times 4$ 행렬이고, $t_i$는 상태 $i$에서 시작한 설비의 고장까지 기대 주수(주)입니다. $L$은 상태 1에서 시작한 설비의 수명(주), $e_1$은 상태 1을 가리키는 단위 벡터입니다.
# - $a_k$는 $k$주 뒤에도 고장 나지 않았을 확률, $\sum_{k=0}^{n-1} a_k = \mathbb{E}[\min(L, n)]$은 한 주기의 기대 길이(주)입니다. 분자는 한 주기의 기대 비용입니다. $n$주까지 살아 있으면(확률 $a_n$) 계획 교체 $C_p$, 아니면 고장 교체 $C_f$입니다.
# - $\rho(n)$과 $\rho_{\mathrm{RTF}}$는 장기 주당 평균 비용(금액/주)입니다. 한 주기의 기대 비용을 기대 길이로 나눈 renewal-reward 정리를 씁니다.
# - 아래 코드의 `Q`, `t`, `alive`, `Cf`, `Cp`, `rate(n)`, `rates`, `n_best`가 각각 $Q$, $t$, $a$, $C_f$, $C_p$, $\rho(n)$, 비교한 값, $n^{*}$입니다.
#
# 아래 셀이 그 모델의 숫자입니다. 행은 지금 상태(1~4와 고장 F), 열은 다음 주 상태입니다. 앞의 네 상태만 떼어 낸 `Q`로 고장까지의 기대 시간을 선형 연립방정식으로 풉니다.

# %%
import sys
import numpy as np

P = np.array([[.80, .15, 0, 0, .05],
              [0, .70, .20, 0, .10],
              [0, 0, .65, .25, .10],
              [0, 0, 0, .60, .40],
              [0, 0, 0, 0, 1.0]])        # 고장(F)은 한 번 들어가면 나오지 않는 상태(absorbing state): 고장 나면 수명이 끝납니다
Q = P[:4, :4]                            # 네 가동 상태 사이의 이동
Cf, Cp = 100.0, 20.0                     # 고장 후 교체 비용, 계획 교체 비용

# 상태 i에서 고장까지의 기대 주수: t_i = 1 + sum_j Q_ij t_j, 즉 (I - Q) t = 1
t = np.linalg.solve(np.eye(4) - Q, np.ones(4))
print("A expected weeks to failure from states 1..4:", np.round(t, 4))

# %% [markdown]
# ## 결과
# **고장까지의 기대 시간.** 상태 1에서 시작한 설비의 고장까지 기대 시간은 9.8214주입니다. 상태 2에서는 6.4286주, 상태 3에서는 4.6429주, 상태 4에서는 2.5주입니다.
#
# 정책 비교를 위해 두 가지를 계산합니다. 고장까지 사용하면 한 주기는 설비 수명이고 비용은 고장 비용 하나이므로, 주당 비용은 고장 비용을 기대 수명으로 나눈 값입니다(renewal-reward). n주마다 교체하면 한 주기는 `min(수명, n)`이고, 비용은 n주까지 살아 있으면 계획 교체, 아니면 고장 교체입니다.

# %%
# 정책 1: 고장까지 사용.  주당 비용 = 고장 비용 / 기대 수명
print(f"B run-to-failure: {Cf / t[0]:.4f} per week")

# 정책 2: n주가 되었을 때 살아 있으면 교체.  주당 비용 = 한 주기의 기대 비용 / 한 주기의 기대 길이
d = np.zeros(5); d[0] = 1; alive = []    # alive[k] = k주 뒤에도 고장 나지 않았을 확률
for k in range(60):
    alive.append(d[:4].sum()); d = d @ P
alive = np.array(alive)

def rate(n):
    pfail = 1 - alive[n]                 # n주 안에 고장 날 확률
    return (Cp * alive[n] + Cf * pfail) / alive[:n].sum()   # E[min(수명, n)] = sum_{k<n} P(수명 > k)

rates = {n: rate(n) for n in range(1, 41)}       # n = 1 ~ 40주 비교
n_best = min(rates, key=rates.get)
print(f"B fixed interval n=4,8,12,{n_best}:", {n: round(float(rates[n]), 4) for n in (4, 8, 12, n_best)})
print(f"B best interval n={n_best} weeks: {rates[n_best]:.4f} per week ({100 * (1 - rates[n_best] / (Cf / t[0])):.1f}% below run-to-failure)")

# %% [markdown]
# **정책 비교 (주당 비용).**
# - 고장까지 사용: 주당 10.1818.
# - 4주마다 교체: 주당 10.2735. 고장까지 사용보다 오히려 비쌉니다.
# - 8주마다 교체: 주당 9.1695. 1주에서 40주까지 비교한 결과 이 간격이 가장 낮았고, 고장까지 사용보다 9.9% 낮습니다.
# - 12주마다 교체: 주당 9.4775.
#
# 이 비율은 가정한 비용 100과 20에서만 성립합니다.
#
# ## 직접 바꿔 보기
# 아래 셀은 교체 간격 n을 바꾸고 주당 비용을 다시 계산합니다. 기본값은 8주이고, 요약의 9.1695가 나옵니다. `n`을 바꿔 보세요(1부터 40까지).

# %%
n = 8                                    # 교체 간격(주)
print(f"{n}주마다 교체: 주당 {rate(n):.4f}")

# %% [markdown]
# ## 검증
# - 기대 고장 시간: 선형 연립방정식으로 푼 9.8214주를 200000번의 시뮬레이션과 비교했습니다. 평균 9.8300 ± 0.0283(95% 구간)입니다. 차이 0.009는 구간 안입니다. 손 계산도 했습니다. 상태 4는 t4 = 1/0.4 = 2.5, 상태 3은 t3 = (1 + 0.25 × 2.5)/0.35 = 4.6429로 일치합니다.
# - 주당 비용: renewal-reward 공식과, 100000주씩 10번 독립 시뮬레이션한 값(평균 ± 95% t 구간)을 비교했습니다.
#   - 고장까지 사용: 공식 10.1818, 시뮬레이션 10.1804 ± 0.0336.
#   - 8주마다 교체: 공식 9.1695, 시뮬레이션 9.1807 ± 0.0629.
#   - 두 경우 모두 공식 값이 구간 안에 있습니다.
#
# 시뮬레이션은 순수 Python 반복문이라 몇 초 걸립니다.

# %%
# 검증 1: 상태 1에서 시작한 설비 200000대의 수명을 직접 시뮬레이션
rng = np.random.default_rng(1)
def life(maxage=10**9):
    s, age = 0, 0
    while s != 4 and age < maxage:
        s = rng.choice(5, p=P[s]); age += 1
    return age, s == 4                   # (산 주 수, 고장 났는가)
runs = [life() for _ in range(200_000)]
lives = np.array([r[0] for r in runs]); all_failed = all(r[1] for r in runs)
print(f"A simulated mean life: {lives.mean():.4f} +- {1.96 * lives.std() / np.sqrt(len(lives)):.4f}")

# 손 계산: 상태 4는 t4 = 1/0.4, 상태 3은 t3 = (1 + 0.25 t4)/0.35
t4 = 1 / 0.4; t3 = (1 + 0.25 * t4) / 0.35
print("hand: t4 =", round(t4, 4), " t3 =", round(t3, 4))

# %%
# 검증 2: 100000주씩 10번 독립 시뮬레이션한 주당 비용(평균과 95% t 구간)
def simulate(n, weeks=100_000):
    cost = clock = 0.0; s = age = 0
    while clock < weeks:
        s = rng.choice(5, p=P[s]); age += 1; clock += 1
        if s == 4: cost += Cf; s = age = 0          # 고장: 고장 비용, 새 설비로 교체
        elif n and age == n: cost += Cp; s = age = 0   # n주가 되면 계획 교체
    return cost / clock
sim_rates = {}
for name, n_ in (("run-to-failure", 0), (f"n={n_best}", n_best)):
    r = np.array([simulate(n_) for _ in range(10)])
    sim_rates[name] = (r.mean(), 2.262 * r.std(ddof=1) / np.sqrt(10))
    print(f"B simulated {name}: {r.mean():.4f} +- {2.262 * r.std(ddof=1) / np.sqrt(10):.4f}")

# %% [markdown]
# 아래 셀은 위 확인과 추가 확인(표의 행 합, 모든 상태의 연립방정식 잔차와 손 계산, 생존 확률 합으로 구한 기대 수명, 모든 교체 간격 1~40에서 수명 분포로 다시 구한 주당 비용, 씨앗 재현)을 `PASS`/`FAIL` 한 줄씩으로 찍습니다. 숫자 검사는 허용오차를 줄에 적고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.

# %%
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

check("P: every row sums to 1, no negative entry, F absorbing (tol 1e-12)",
      bool(np.all(np.abs(P.sum(axis=1) - 1) <= 1e-12) and np.all(P >= 0) and P[4, 4] == 1.0 and np.all(P[4, :4] == 0)))
check("A: first-step equations t = 1 + Q t hold for every state (tol 1e-12)", bool(np.all(np.abs(t - (1 + Q @ t)) <= 1e-12)))
t_hand = np.empty(4)                       # back-substitution by hand, from state 4 down to state 1
t_hand[3] = 1 / (1 - Q[3, 3])
for i in (2, 1, 0):
    t_hand[i] = (1 + Q[i, i + 1] * t_hand[i + 1]) / (1 - Q[i, i])
check("A: hand back-substitution t4, t3, t2, t1 = linear solve, every state (tol 1e-12)", bool(np.all(np.abs(t_hand - t) <= 1e-12)))
dd = np.zeros(5); dd[0] = 1; tail = 0.0       # E[life] = sum_k P(life > k): second route, 2000 terms
for k in range(2000):
    tail += dd[:4].sum(); dd = dd @ P
check("A: expected life from state 1 = sum of survival probabilities (tol 1e-9)", abs(tail - t[0]) <= 1e-9)
check("A: every one of the 200000 simulated lives ended in a failure (exact)", bool(all_failed))
check("A: simulated mean life inside its 95 % interval around the linear solve", abs(lives.mean() - t[0]) <= 1.96 * lives.std() / np.sqrt(len(lives)))

# B: cost rate for every n by the life-length distribution (no survival table): P(L = k) from the chain
dd = np.zeros(5); dd[0] = 1; pl = []
for k in range(1, 61):
    nxt = dd @ P; pl.append(nxt[4] - dd[4]); dd = nxt          # probability of failing exactly in week k
pl = np.array(pl)
def rate2(n):
    surv = 1 - pl[:n].sum()
    return (Cp * surv + Cf * (1 - surv)) / (np.arange(1, n + 1) @ pl[:n] + n * surv)
check("B: cost rate for every n = 1 to 40 by the life-length distribution (tol 1e-12)",
      bool(all(abs(rate2(n) - rates[n]) <= 1e-12 * (1 + rates[n]) for n in range(1, 41))))
check("B: best interval is the same by both routes (exact)", min(range(1, 41), key=rate2) == n_best)
check("B: run-to-failure rate = failure cost / expected life from the sum route (tol 1e-9)", abs(Cf / tail - Cf / t[0]) <= 1e-9)
check("B: simulated run-to-failure rate inside its 95 % interval around the formula", abs(sim_rates["run-to-failure"][0] - Cf / t[0]) <= sim_rates["run-to-failure"][1])
check(f"B: simulated n={n_best} rate inside its 95 % interval around the formula", abs(sim_rates[f"n={n_best}"][0] - rates[n_best]) <= sim_rates[f"n={n_best}"][1])

def repeat(seed):
    global rng
    rng = np.random.default_rng(seed)
    return [life()[0] for _ in range(300)] + [simulate(n_best, weeks=500)]
check("simulation reproducible: same seed gives the same lives and cost rate (exact)", repeat(5) == repeat(5))

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 연립방정식으로 푼 기대 고장 시간, 생존 확률의 합, 시뮬레이션이 서로 맞고, 교체 간격 1~40 모두에서 두 공식이 같은 주당 비용을 냅니다. 그래서 8주 교체가 고장까지 사용보다 9.9% 낮다는 결과는 계산 실수가 아니라 가정한 전이확률과 비용의 결과입니다. 4주 교체는 고장까지 사용보다 비싸므로, 너무 이른 계획 교체는 오히려 손해라는 점도 같이 읽어야 합니다.

# %% [markdown]
# ## 한계
# - 시뮬레이션은 두 정책(고장까지 사용, 8주 교체)만 돌렸습니다. 4주와 12주 값은 공식에만 근거합니다.
# - 교체는 즉시 이루어진다고 가정했고, 가동 중단 손실은 고장 비용에 들어 있다고 보았습니다.
# - 정책은 설비 나이만 보고, 관측한 상태(진동, 온도 등)는 쓰지 않습니다. 상태를 보고 교체하는 condition-based 규칙이 더 낮은 비용을 낼 수 있으나 이 예제는 만들지 않았습니다.
# - 전이확률과 비용은 가정한 값입니다. 실제 설비에서는 고장 이력으로 추정해야 하고, 그 추정의 오차는 이 예제에 포함되어 있지 않습니다.
# - 설비 한 대의 모델입니다. 여러 대, 예비 부품, 정비 인력 제약은 다루지 않습니다.
# - 회사 제품이나 데이터로 시험한 결과가 아닙니다.
#
# ## 교육자료
# **정책 자료:** NTNU TPK4120/PK8207 "Chapter 12 - Preventive Maintenance", 강의 요약, Jørn Vatn, NTNU. Rausand, Barros, Hoyland, *System Reliability Theory* (Wiley, 2021) 12장에 기반합니다.
# - URL: https://jvatn.folk.ntnu.no/eLearning/PK8207/LectureNotes/PK8207PreventiveMaintenance.pdf
# - 갱신일: 1쪽에 "Updated 2022-01-22".
# - 라이선스: 명시되어 있지 않습니다. PDF와 디렉터리 목록에서 이용 조건을 찾지 못했습니다. 링크로만 인용하고, 아래 짧은 인용 외에는 옮기지 않습니다.
# - 가르치는 범위: 2-3쪽 단위 시간당 비용 E[C(T_R)]/E[T_R], 3-5쪽 age replacement policy, 5-6쪽 block replacement policy.
# - 정확한 인용:
#   - 3쪽: "To optimize maintenance we would like to minimize the cost per unit time."
#   - 5쪽: "In a block replacement policy we would like to replace an item at a specific point of time."
# - 이 자료에는 Markov chain이 없고 고장까지 사용하는 비교용 정책도 따로 없습니다.
#
# **이론 자료 (Markov chain과 renewal-reward):** MIT 6.262 Discrete Stochastic Processes, Robert G. Gallager, 교재 *Stochastic Processes: Theory for Applications* (Draft, December 2, 2013).
# - URL: https://ocw.mit.edu/courses/6-262-discrete-stochastic-processes-spring-2011/resources/6_262_s_11_coursetextbookpdf_pdf/
# - 라이선스: CC BY-NC-SA 4.0.
# - 가르치는 범위: 3.5절 "Markov chains with rewards", 예 3.5.1 "Expected first-passage time"(본문 123-124쪽 부근)과 4.4절 "Renewal-reward processes; time-averages". 쪽 번호는 본문 머리글 기준이며 목차의 번호와 다릅니다.
# - 정확한 인용:
#   - 예 3.5.1: "we can modify the chain to convert the final state, say state 1, into a trapping state"
#   - 4.4절: "R(t) models a rate at which the process is accumulating a reward."
# - 수준은 대학원 첫해 확률론입니다. 이 구간에는 교체 정책 예제가 없습니다.
#
# 두 자료 모두 도구 튜토리얼이 아닙니다. 한 자료로 전체를 가르치는 공개 자료는 찾지 못해 둘로 나눴고, 정책 자료의 라이선스는 명시되어 있지 않습니다.
#
# ## 도구와 버전
# - numpy 2.5.4, scipy 1.18.1 (Python 3.12.12). 이 예제는 OR 솔버를 쓰지 않습니다. 선형 연립방정식(`numpy.linalg.solve`)과 행렬 계산만 씁니다.
# - `requirements.txt`에는 scipy와 simpy 4.1.2도 적혀 있으나 `model.py`는 numpy만 호출합니다.
# - 라이선스: numpy는 BSD 계열로 알려져 있습니다(일반 지식이며 검증 노트에서 확인하지 않았습니다).
# - 검증 중 발견한 API 변경은 없습니다.
