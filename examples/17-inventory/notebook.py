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
# # 카드 17. 재고와 안전재고 (newsvendor, 동적계획법)
#
# 이 노트북은 요약(`summaries/17.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 합성 값이며 실제 데이터가 아닙니다. 값을 바꿔 다시 실행해도 됩니다.
#
# ## 문제
# 시즌 물량을 미리 만들어 두어야 하는데 수요는 확정되지 않습니다. 적게 만들면 팔 수 있었던 물량을 놓칩니다. 많이 만들면 남은 물량을 싸게 처분해야 합니다. 정기적으로 재고를 보고 발주하는 라인에서는 발주 때마다 고정비가 들어서, 매주 조금씩 사는 것과 가끔 많이 사는 것 사이에서 결정해야 합니다. 두 경우 모두 질문은 같습니다. 얼마를, 언제 만들거나 주문할 것인가입니다. 이 선택이 결품 손실과 재고 비용을 함께 좌우합니다.

# %% [markdown]
# ## 모델
# 예제의 데이터는 모두 합성 데이터입니다. 두 부분으로 나뉩니다.
#
# **A. newsvendor (한 시즌, 한 번의 결정).**
# - 결정 변수: 생산량 Q 하나.
# - 수요: 평균 100, 표준편차 20인 정규분포.
# - 비용: 단위 원가 4, 판매가 10, 남은 물량의 잔존가치(salvage) 1.
# - 목적: 기대 이익 최대화.
# - 한 개 모자랄 때의 손실은 10-4=6이고, 한 개 남을 때의 손실은 4-1=3입니다. 두 값으로 critical ratio 6/9 = 0.6667을 얻습니다.
# - 최적 Q는 수요 분포에서 누적확률 0.6667이 되는 지점입니다.
#
# **B. 6기간 periodic review 재고 정책 (동적계획법).**
# - 결정 변수: 기간마다 현재 재고 위치(inventory position)에서 얼마까지 올려 발주할지.
# - 수요: 기간당 평균 5인 Poisson 분포.
# - 비용: 발주 1회당 고정비 K=20, 단위 발주비 2, 기간당 단위 보유비 1, 기간당 단위 부족(backlog)비 5. 부족분은 이월되며, 재고 위치가 음수이면 이월 부족분입니다.
# - 목적: 6기간 기대 총비용 최소화. 마지막에 남는 재고의 가치는 0으로 둡니다.
# - OR 분류: 확률적 재고 모형(stochastic inventory). A는 닫힌 해가 있는 단일 기간 모형이고, B는 backward recursion으로 푸는 동적계획법(DP)입니다. DP는 라이브러리 없이 직접 짠 반복문입니다.
#
# ### 입력 자료
# | A. newsvendor | 값 | 단위 |
# |---|---:|---|
# | 수요 평균 $\mu$ | 100 | 개 |
# | 수요 표준편차 $\sigma$ | 20 | 개 |
# | 단위 원가 $c$ | 4 | 금액/개 |
# | 판매가 $p$ | 10 | 금액/개 |
# | 잔존가치 $v$ | 1 | 금액/개 |
#
# | B. 6기간 재고 정책 | 값 | 단위 |
# |---|---:|---|
# | 기간 수 $T$ | 6 | 기간 |
# | 발주 고정비 $K$ | 20 | 금액/회 |
# | 단위 발주비 $c_u$ | 2 | 금액/개 |
# | 보유비 $h$ | 1 | 금액/(개·기간) |
# | 부족(backlog)비 $b$ | 5 | 금액/(개·기간) |
# | 기간 수요 평균 $\lambda$ (Poisson) | 5 | 개/기간 |
#
# ### 수식
# 이 카드는 선형계획이 아니라 확률적 재고 모형이므로, 수식은 newsvendor의 기대 이익과 최적 조건, 그리고 6기간 동적계획법의 Bellman 방정식입니다.
#
# $$
# \begin{aligned}
# \max_{Q \ge 0} \; \mathbb{E}[\pi(Q)] &= p\, \mathbb{E}[\min(D, Q)] + v\, \mathbb{E}[(Q - D)^+] - c\, Q && \text{(A expected profit)} \\
# F(Q^*) &= \frac{p - c}{(p - c) + (c - v)} = \mathrm{CR} && \text{(A critical ratio)} \\
# Q^* &= \mu + \sigma\, \Phi^{-1}(\mathrm{CR}) && \text{(A closed form)} \\
# V_{T+1}(x) &= 0 && \forall\, x \quad \text{(B terminal value)} \\
# V_t(x) &= \min_{y \in \{x, \dots, 40\}} \left\{ K\, \mathbf{1}[y > x] + c_u (y - x) + G_t(y) \right\} && \forall\, x,\, t \quad \text{(B Bellman)} \\
# G_t(y) &= \sum_{d=0}^{d_{\max}} \pi_d \left[ h\, (y - d)^+ + b\, (d - y)^+ + V_{t+1}\!\left(\mathrm{clip}(y - d)\right) \right] && \forall\, y,\, t \quad \text{(B expected cost after ordering)} \\
# \text{order up to } S_t \text{ if } x \le s_t, & \text{ otherwise do not order} && \text{(B } (s, S) \text{ policy)}
# \end{aligned}
# $$
#
# 여기서
# - $D$는 수요(A에서는 정규분포 $N(\mu, \sigma^2)$), $F$는 그 누적분포, $\Phi^{-1}$는 표준정규분포의 역누적분포, $(z)^+ = \max(z, 0)$입니다. $Q$는 결정 변수인 생산량입니다.
# - B에서 $x$는 기간 처음의 재고 위치(음수는 이월 부족분), $y \in \{x, \dots, 40\}$는 발주 뒤의 재고 위치(결정 변수, 격자 상한 40), $\pi_d$는 기간 수요가 $d$일 확률(Poisson, $d_{\max} = 25$에서 잘라 남은 확률을 마지막 값에 더함), $V_t(x)$는 기간 $t$부터 끝까지의 기대 비용입니다.
# - $\mathrm{clip}$은 재고 위치를 격자 $[-40, 40]$ 안으로 자르는 연산입니다. $s_t, S_t$는 구한 정책의 발주점과 발주 후 수준입니다.
# - 아래 코드의 `mu`, `sd`, `c`, `p`, `v`, `CR`, `Q_star`가 A의 기호이고, `V`, `G`, `pd`, `K`, `cu`, `h`, `b`, `pol`이 B의 $V$, $G$, $\pi$, $K$, $c_u$, $h$, $b$, 정책 $y$입니다.
#
# 아래 셀은 A의 숫자와 닫힌 해입니다. 최적 Q는 수요 분포에서 critical ratio가 되는 지점이라 분포의 역함수 한 번으로 구합니다.

# %%
import sys
import numpy as np
from scipy.stats import norm, poisson
from scipy.integrate import quad

mu, sd = 100.0, 20.0          # 수요 ~ 정규분포(평균, 표준편차)
c, p, v = 4.0, 10.0, 1.0      # 단위 원가, 판매가, 남은 물량의 잔존가치
Cu, Co = p - c, c - v         # 한 개 모자랄 때의 손실, 한 개 남을 때의 손실
CR = Cu / (Cu + Co)           # critical ratio
Q_star = mu + sd * norm.ppf(CR)   # 닫힌 해: Q* = F^-1(CR)
print(f"A closed form: CR={CR:.4f}  Q*={Q_star:.3f}")

# %% [markdown]
# 다음 셀은 수요 밀도를 수치 적분해 기대 이익을 구하고, 정수 Q를 0부터 200까지 전부 비교합니다.

# %%
def profit_exact(Q):          # 수요 밀도를 수치 적분한 기대 이익
    sold = quad(lambda d: min(d, Q) * norm.pdf(d, mu, sd), mu - 8 * sd, mu + 8 * sd)[0]
    return p * sold + v * (Q - sold) - c * Q

grid = np.arange(0, 201)
best = grid[np.argmax([profit_exact(q) for q in grid])]
print(f"A integral at Q*: {profit_exact(Q_star):.3f}   best integer Q over 0..200: {best}")

# %% [markdown]
# ## 결과
# **A. newsvendor.** critical ratio는 0.6667이고 닫힌 해는 Q*=108.615입니다. 정수로 제한하면 최적 생산량은 109입니다(수치 적분으로 0부터 200까지 전수 비교). Q*에서의 기대 이익은 수치 적분으로 534.552입니다. 몬테카를로 시뮬레이션(난수 10^6개)으로는 534.545 ± 0.255(95% 구간)입니다. 기대 이익 곡선이 최적점 부근에서 평평해서, 108.615와 109는 이익 차이가 거의 없습니다.
#
# ## 직접 바꿔 보기
# 아래 셀은 생산량 Q를 바꾸고 기대 이익을 다시 계산합니다. 기본값은 닫힌 해 Q*이고, 수치 적분 값 534.552가 나옵니다. `Q`를 바꿔 보세요.

# %%
Q = Q_star                    # 생산량(기본값은 닫힌 해)
print(f"Q={Q:.3f}: 기대 이익(수치 적분) = {profit_exact(Q):.3f}")

# %% [markdown]
# 이제 B입니다. 재고 위치는 -40에서 40까지의 격자이고, 기간을 거꾸로 거슬러 올라가며(backward recursion) 각 재고 위치에서 최선의 발주 후 수준을 고릅니다.

# %%
T, K, cu, h, b = 6, 20.0, 2.0, 1.0, 5.0      # 기간 수, 발주 고정비, 단위 발주비, 보유비, 부족비
lam = 5.0; dmax = 25
pd = poisson.pmf(np.arange(dmax + 1), lam); pd[-1] += 1 - pd.sum()    # 기간 수요 분포
lo, hi = -40, 40; X = np.arange(lo, hi + 1)    # 재고 위치(음수는 이월 부족분)
V = np.zeros(len(X)); pol = []                 # V[x] = 앞으로의 기대 비용, 마지막 가치 0
for t in range(T - 1, -1, -1):
    Vn = np.empty(len(X)); order_to = np.empty(len(X), int)
    # y까지 올려 놓았을 때 이번 기간 보유/부족 비용과 다음 기간 비용의 기댓값
    G = np.array([sum(pd[d] * (h * max(y - d, 0) + b * max(d - y, 0) + V[min(max(y - d, lo), hi) - lo])
                      for d in range(dmax + 1)) for y in X])
    for i, x in enumerate(X):
        cand = [(K * (y > x) + cu * (y - x) + G[j], y) for j, y in enumerate(X) if y >= x]
        Vn[i], order_to[i] = min(cand)
    V = Vn; pol.insert(0, order_to)
x0 = 0
print(f"B DP expected total cost from x0={x0}: {V[x0 - lo]:.3f}")

# %% [markdown]
# 정책이 (s, S) 형태인지 1, 4, 6기간에서 확인합니다. 재고 위치가 s 이하이면 모두 같은 수준 S까지 올려 발주하고, s보다 크면 발주하지 않아야 합니다.

# %%
for t in (0, 3, 5):
    s_ = max(x for x, y in zip(X, pol[t]) if y > x); S_ = pol[t][X.tolist().index(s_)] if s_ else 0
    ords = pol[t] > X
    assert ords[X <= s_].all() and not ords[X > s_].any() and len(set(pol[t][ords])) == 1, "not (s,S)"
    print(f"B period {t + 1}: order when stock <= s={s_}, order up to S={S_}")

# %% [markdown]
# **B. 6기간 DP.** 재고 위치 0에서 시작할 때 기대 총비용은 144.667입니다. 최적 정책은 (s, S) 형태입니다. 재고 위치가 s 이하이면 S까지 올려 발주하고, 아니면 발주하지 않습니다.
# - 1기간: 재고 위치가 2 이하이면 15까지 발주 (s=2, S=15).
# - 4기간: 3 이하이면 13까지 발주 (s=3, S=13).
# - 6기간: -4 이하이면 5까지 발주 (s=-4, S=5). 마지막 기간에는 이월 부족이 4 이하로 깊어야 발주합니다.
#
# ## 검증
# 독립 방법 두 가지입니다.
# - A: 닫힌 해 Q*=108.615를 두 가지 전수 탐색과 비교했습니다. 수치 적분 기준 최적 정수는 109, 난수 10^6개 기준 최적 정수도 109입니다. 기대 이익은 적분 534.552, 시뮬레이션 534.545 ± 0.255로 일치합니다.
# - B: DP가 구한 정책을 그대로 200000번 독립 시뮬레이션했습니다. DP의 기대 총비용 144.667, 시뮬레이션 144.692 ± 0.088입니다. 차이 0.025는 구간 안입니다.
# - (s, S) 구조는 코드의 assert로 1, 4, 6기간에서 확인했습니다.

# %%
# 검증 A: 난수로 전수 탐색. 같은 수요 난수를 모든 Q에 씁니다.
rng = np.random.default_rng(42)
D = np.maximum(rng.normal(mu, sd, 10**6), 0)       # 몬테카를로 수요 난수
def profit_mc(Q):
    s = np.minimum(D, Q); return (p * s + v * (Q - s) - c * Q).mean()
s = np.minimum(D, Q_star)
mc_se = (p * s + v * (Q_star - s) - c * Q_star).std() / 1e3
mc_Q = profit_mc(Q_star)
print(f"A Monte Carlo at Q*: {mc_Q:.3f} +- {1.96 * mc_se:.3f}")
best_mc = grid[np.argmax([profit_mc(q) for q in grid])]
print(f"A best integer Q by Monte Carlo: {best_mc}")

# %%
# 검증 B: DP가 구한 정책을 그대로 따라 6기간을 200000번 독립 시뮬레이션
def simulate_policy(seed, N=200_000):
    rng = np.random.default_rng(seed)
    x = np.zeros(N, int); cost = np.zeros(N)
    for t in range(T):
        y = pol[t][np.clip(x, lo, hi) - lo]             # 정책이 정한 발주 후 수준
        cost += K * (y > x) + cu * (y - x)
        d = rng.poisson(lam, N).clip(max=dmax)
        cost += h * np.maximum(y - d, 0) + b * np.maximum(d - y, 0)
        x = y - d
    return cost.mean(), 1.96 * cost.std() / np.sqrt(N)

sim_mean, sim_half = simulate_policy(7)
print(f"B simulated cost: {sim_mean:.3f} +- {sim_half:.3f}")

# %% [markdown]
# 아래 셀은 위 확인과 몇 가지 추가 확인(씨앗 재현, 수요 분포의 합, 모든 시작 재고에서의 정확한 정책 평가, 여섯 기간 모두의 (s, S) 구조)을 `PASS`/`FAIL` 한 줄씩으로 다시 찍습니다. 숫자 검사는 허용오차를 줄에 적고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.

# %%
verdicts, failed = [], []
def check(name, ok):
    verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok: failed.append(name)

check("A: demand cdf at Q* = critical ratio (tol 1e-12)", abs(norm.cdf((Q_star - mu) / sd) - CR) <= 1e-12)
check("A: best integer Q by integration is floor or ceiling of Q* (exact)", int(best) in (int(np.floor(Q_star)), int(np.ceil(Q_star))))
check("A: best integer Q by Monte Carlo = best by integration (exact)", int(best_mc) == int(best))
check("A: Monte Carlo profit at Q* inside its 95 % interval around the integral", abs(mc_Q - profit_exact(Q_star)) <= 1.96 * mc_se)
check("A: Monte Carlo reproducible, same seed gives the same draws (exact)",
      np.array_equal(np.maximum(np.random.default_rng(42).normal(mu, sd, 10**6), 0), D))
check("B: demand pmf sums to 1 (tol 1e-12)", abs(pd.sum() - 1) <= 1e-12)

def is_sS(po):
    """Order exactly when stock <= s, and always up to the same level S."""
    ords = po > X
    if not ords.any():
        return True
    s_ = X[ords].max()
    return bool(ords[X <= s_].all() and not ords[X > s_].any() and len(set(po[ords])) == 1)
check("B: policy is (s,S) in every one of the 6 periods (exact)", all(is_sS(po) for po in pol))

def eval_policy():
    """Expected cost of the DP policy from every start level, by pushing the state distribution forward (no DP, no sampling)."""
    out = np.zeros(len(X))
    for i0 in range(len(X)):
        dist = np.zeros(len(X)); dist[i0] = 1.0; total = 0.0
        for t in range(T):
            nxt = np.zeros(len(X))
            for i, x in enumerate(X):
                if dist[i] == 0: continue
                y = pol[t][i]
                total += dist[i] * (K * (y > x) + cu * (y - x)
                                    + sum(pd[d] * (h * max(y - d, 0) + b * max(d - y, 0)) for d in range(dmax + 1)))
                for d in range(dmax + 1):
                    nxt[min(max(y - d, lo), hi) - lo] += dist[i] * pd[d]
            dist = nxt
        out[i0] = total
    return out
check("B: forward evaluation of the DP policy = DP value at every start level (tol 1e-9)",
      bool(np.all(np.abs(eval_policy() - V) <= 1e-9 * (1 + np.abs(V)))))
check("B: simulated cost of the DP policy inside its 95 % interval around the DP value", abs(sim_mean - V[x0 - lo]) <= sim_half)
check("B: simulation reproducible, same seed gives the same cost (exact)", simulate_policy(7)[0] == sim_mean)

print("\n== 검증 ==")
print("\n".join(verdicts))
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 닫힌 해와 두 가지 전수 탐색이 같은 정수 109를 가리키고, DP의 기대 비용이 정책을 앞으로 계산한 값, 그리고 시뮬레이션과 모두 맞습니다. 여섯 기간 모두 (s, S) 형태라는 것도 확인했으므로, 이 작은 모형에서는 "재고가 s 이하로 내려가면 S까지 채운다"는 규칙을 기간별로 읽어 쓸 수 있습니다. 다만 수요 분포와 비용은 가정한 값이어서 실제 라인의 s와 S를 말해 주지는 않습니다.

# %% [markdown]
# ## 한계
# - B의 시뮬레이션은 DP와 같은 정책과 같은 수요 모형을 씁니다. 계산이 맞는지는 확인하지만 모형의 가정이 현실에 맞는지는 확인하지 않습니다.
# - 출력에 s와 S를 보여 주는 것은 1, 4, 6기간뿐입니다. (s, S) 구조 자체는 검증 절의 검사가 여섯 기간 모두에서 확인합니다.
# - 수요 분포와 비용은 모두 가정한 값입니다. 실제 수요 분포를 추정하는 일, 납기(lead time) 지연, 여러 품목, 공급 제약은 다루지 않습니다.
# - A는 한 번의 결정만 다룹니다. 정규분포 수요는 음수가 될 수 있어 시뮬레이션에서는 0으로 잘랐습니다.
# - 재고가 -40에서 40 사이, 발주량이 40 이하인 격자에서만 푼 작은 예제입니다. 품목과 기간이 늘면 상태 공간이 빠르게 커집니다.
# - 회사 제품이나 데이터로 시험한 결과가 아닙니다.
#
# ## 교육자료
# **주 자료:** MIT 2.854(F16) Introduction To Manufacturing Systems, "Inventory" 슬라이드, Stanley B. Gershwin, MIT.
# - URL: https://ocw.mit.edu/courses/2-854-introduction-to-manufacturing-systems-fall-2016/resources/mit2_854f16_inventory/
# - 라이선스: CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/). 날짜는 페이지에 없고 슬라이드에 "Copyright c 2016 Stanley B. Gershwin"이 적혀 있습니다.
# - 가르치는 범위: 슬라이드 13-42(newsvendor 모형 14, 기대 이익 18-28, critical ratio 25와 28, 정규 수요 38-39). 이후 EOQ 43-55, base-stock 57-84.
# - 정확한 인용:
#   - 25쪽: "Buy enough stock to satisfy demand 100K% of the time"
#   - 28쪽: "r − c > 0 is the marginal profit when x < w."
# - 이 자료에는 동적계획법과 (s, S) 유도가 없습니다.
#
# **보조 자료 (DP 형태):** MIT 6.231 Dynamic Programming and Stochastic Control, Lecture 4, Dimitri P. Bertsekas, Fall 2015.
# - URL: https://ocw.mit.edu/courses/6-231-dynamic-programming-and-stochastic-control-fall-2015/4e20b9286f6118bbb5015252102dd028_MIT6_231F15_Lec4.pdf
# - 8-10쪽 "Inventory Control": DP 점화식과 base-stock 결과. 대학원 수준의 간결한 슬라이드이며 숫자 예제는 없습니다. 인용: 9쪽 "Gk (y) = cy + H(y) + E Jk+1 (y − w)" (수식).
# - 라이선스: 이 강의의 라이선스 문구는 확인하지 못했습니다. PDF 하단은 ocw.mit.edu/terms를 가리킵니다. OCW 기본값은 CC BY-NC-SA 4.0이지만 이 강의에서 확인한 것은 아닙니다.
# - 주 자료와 보조 자료 모두 도구 튜토리얼이 아닌 강의 슬라이드입니다. 기간이 여러 개인 (s, S) 정책을 라이선스가 명확하게 다루는 공개 강의 자료는 찾지 못했습니다.
#
# ## 도구와 버전
# - numpy 2.5.4, scipy 1.18.1 (Python 3.12.12). 이 예제는 OR 솔버를 쓰지 않습니다. 정규분포 계산(`scipy.stats`)과 수치 적분(`scipy.integrate`)만 씁니다.
# - `requirements.txt`에는 simpy 4.1.2도 적혀 있으나 이 예제는 호출하지 않습니다.
# - 라이선스: numpy와 scipy는 BSD 계열로 알려져 있습니다(일반 지식이며 검증 때 확인하지 않았습니다).
# - 검증 중 발견한 API 변경은 없습니다.
