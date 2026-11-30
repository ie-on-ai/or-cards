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
# # 카드 18. WIP, cycle time, dispatching (SimPy)
#
# 이 노트북은 요약(`summaries/18.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 도착과 처리 시간은 난수로 만든 가상 값이며 실제 데이터가 아닙니다. 마지막 시뮬레이션 셀은 약 1분 걸립니다.
#
# ## 문제
# 설비 한 대 앞에 WIP가 쌓이고 cycle time이 늘어납니다. 설비 가동률이 100%에 가까울수록 대기가 급격히 길어집니다. 결정 사항은 두 가지입니다. 설비를 얼마나 바쁘게 돌릴지, 대기 중인 작업을 어떤 순서로 집을지입니다. 라인을 바꾸기 전에 컴퓨터에서 규칙을 먼저 시험할 수 있으면 비용이 들지 않습니다.

# %% [markdown]
# ## 모델
# - 대상: 설비 한 대와 그 앞의 대기열. 작업은 무작위로 도착하고, 설비는 한 번에 한 작업만 처리합니다.
# - M/M/1 대기열: 도착 간격과 처리 시간이 모두 지수분포입니다. 서버는 한 대입니다.
# - 도착률 lambda = 1 job/hour. 처리율 mu = 1/rho. 즉 평균 처리 시간은 rho 시간입니다. 가동률(utilisation) rho는 0.5, 0.8, 0.95 세 가지입니다.
# - 닫힌 식: Wq = rho/(mu - lambda), L = rho/(1 - rho). Wq는 대기 시간, L은 시스템 안의 평균 작업 수(대기열과 처리 중 포함)입니다.
# - Little's law: L = lambda x W. WIP = throughput x cycle time과 같은 관계입니다.
# - 비교할 규칙: FIFO(먼저 온 작업 먼저)와 SJF(shortest job first, 처리 시간이 짧은 작업 먼저, 비선점). 두 규칙에 같은 도착 시각과 작업 크기를 줍니다.
# - OR 분류: queueing 이론과 이산 사건 시뮬레이션(discrete-event simulation). 최적화 모델이 아닙니다. "무슨 일이 일어나는가"에 답하고, "무엇이 최선인가"에는 답하지 않습니다.
# - 시뮬레이션 설정: 가동률마다 20회 반복, 회당 50,000시간, 앞 5,000시간은 버립니다(warm-up).
#
# ### 입력 자료
# | 가동률 $\rho$ | 도착률 $\lambda$ (job/h) | 처리율 $\mu = \lambda/\rho$ (job/h) | 평균 처리 시간 $1/\mu$ (h) | 반복 $R$ (회) | 회당 시간 $T$ (h) | 버리는 앞 시간 $T_0$ (h) |
# |---:|---:|---:|---:|---:|---:|---:|
# | 0.5 | 1 | 2 | 0.5 | 20 | 50,000 | 5,000 |
# | 0.8 | 1 | 1.25 | 0.8 | 20 | 50,000 | 5,000 |
# | 0.95 | 1 | 1.0526 | 0.95 | 20 | 50,000 | 5,000 |
#
# ### 수식
# 이 카드는 최적화 모델이 아니라 시뮬레이션이므로, 수식은 시뮬레이션이 구현하는 논리(도착, 규칙별 시작 시각, 측정값)와 비교할 닫힌 식입니다.
#
# $$
# \begin{aligned}
# t_k &= t_{k-1} + a_k, \quad a_k \sim \mathrm{Exp}(\lambda), \quad s_k \sim \mathrm{Exp}(\mu) && \text{(arrivals and job sizes)} \\
# b_k &= \max\left(t_k,\; e_{k-1}\right), \quad e_k = b_k + s_k && \text{(FIFO start and end)} \\
# \text{next job at time } \tau &= \arg\min_{k \in Q(\tau)} s_k && \text{(SJF, non-preemptive)} \\
# \hat W_q &= \frac{1}{|K|} \sum_{k \in K} \left(b_k - t_k\right), \quad K = \{k : t_k \ge T_0,\ b_k \le T\} && \text{(sampled wait)} \\
# \hat L &= \frac{1}{T - T_0} \int_{T_0}^{T} N(t)\, dt && \text{(time-average jobs in system)} \\
# \rho &= \frac{\lambda}{\mu}, \quad W_q = \frac{\rho}{\mu - \lambda}, \quad L = \frac{\rho}{1 - \rho} && \text{(M/M/1 closed forms, FIFO)} \\
# L &= \lambda W, \quad W = W_q + \frac{1}{\mu} && \text{(Little)} \\
# W_q^{\mathrm{SJF}} &= \int_0^\infty \frac{\lambda E[S^2]/2}{\left(1 - \rho(x)\right)^2}\, \mu e^{-\mu x}\, dx, \quad \rho(x) = \lambda \left(\tfrac{1}{\mu} - \left(x + \tfrac{1}{\mu}\right) e^{-\mu x}\right) && \text{(Phipps/Schrage)} \\
# \mathrm{CI} &= \bar x \pm t_{0.975,\,R-1}\, \frac{s}{\sqrt{R}} && \text{(95 \% interval over runs)}
# \end{aligned}
# $$
#
# 여기서
# - $k$는 작업 번호, $t_k$는 도착 시각(h), $a_k$는 도착 간격(h), $s_k$는 처리 시간(h)입니다. $\mathrm{Exp}(\lambda)$는 평균 $1/\lambda$인 지수분포입니다.
# - $b_k$는 처리 시작 시각, $e_k$는 처리 끝 시각(h)입니다. FIFO에서는 앞 작업이 끝났거나 자신이 도착한 시각 중 늦은 쪽에서 시작합니다. SJF에서는 설비가 비는 시각 $\tau$에 기다리는 작업 $Q(\tau)$ 중 처리 시간이 가장 짧은 것을 집습니다.
# - $K$는 warm-up 뒤($t_k \ge T_0$)에 도착했고 지평 $T$ 안에 처리를 시작한($b_k \le T$) 작업의 집합(기다림은 처리가 시작될 때 기록됩니다), $N(t)$는 시각 $t$에 시스템 안에 있는 작업 수(대기열과 처리 중)입니다.
# - $\rho$는 가동률, $W_q$는 평균 대기 시간(h), $W$는 평균 체류 시간(h), $L$은 시스템 안 평균 작업 수입니다. $E[S^2] = 2/\mu^2$는 지수분포 처리 시간의 이차 모멘트입니다.
# - 마지막 줄의 $\bar x$와 $s$는 20회 반복의 평균과 표준편차, $t_{0.975,\,R-1}$는 자유도 $R-1$인 t분포의 97.5% 분위수입니다.
# - 아래 코드의 `LAM`, `mu`, `HORIZON`, `WARM`, `REPS`가 $\lambda$, $\mu$, $T$, $T_0$, $R$이고, `simulate()`가 앞의 세 줄과 측정값 두 줄을, `sjf_theory()`가 SJF 식을 구현합니다.
#
# 도구: SimPy 4.1.2, Python 3.12.12, numpy 2.5.4, scipy 1.18.1. 라이선스는 MIT입니다(작성 때의 solver 조사 기준). 규칙 비교는 SimPy의 PriorityResource로 구현했습니다. FIFO는 우선순위를 모두 같게 두고, SJF는 작업 크기를 우선순위로 둡니다.

# %%
import math, random, statistics as st, sys
import numpy as np, simpy
from scipy import integrate, stats

LAM, HORIZON, WARM, REPS = 1.0, 50_000.0, 5_000.0, 20   # 시간당 도착, 시뮬레이션 시간, 버리는 앞 시간, 반복 횟수

def make_jobs(rng, mu):
    """도착 시각과 처리 시간을 만듭니다. FIFO와 SJF가 같은 작업을 받도록 한 번만 만듭니다."""
    t, jobs = 0.0, []
    while t < HORIZON:
        t += rng.expovariate(LAM)
        jobs.append((t, rng.expovariate(mu)))
    return jobs

# %% [markdown]
# ## 풀기
# 작업마다 SimPy 프로세스를 하나 만들고, 설비는 한 대짜리 `PriorityResource`로 둡니다. FIFO는 우선순위를 모두 0으로 두어 도착 순서대로 처리되게 하고, SJF는 작업 크기를 우선순위로 씁니다. 대기 시간은 warm-up 뒤에 도착한 작업만 모으고, 시스템 안 평균 작업 수 L은 시간 평균으로 셉니다.

# %%
def simulate(jobs, rule):
    env = simpy.Environment()
    tool = simpy.PriorityResource(env, capacity=1)
    waits = []
    state = {"n": 0, "last": WARM, "area": 0.0, "arrived": 0, "departed": 0, "work": 0.0}

    def tick(delta):                      # warm-up 뒤 시스템 안(대기열 + 처리 중) 작업 수의 시간 평균
        now = max(env.now, WARM)
        state["area"] += state["n"] * (now - state["last"])
        state["last"] = now
        state["n"] += delta
        state["arrived"] += delta > 0     # 검증용 계수: 들어온 작업, 나간 작업
        state["departed"] += delta < 0

    def job(arrive, size):
        yield env.timeout(arrive)
        tick(+1)
        with tool.request(priority=size if rule == "SJF" else 0) as req:   # FIFO는 모두 같아 도착 순서
            yield req
            if arrive >= WARM:
                waits.append(env.now - arrive)                             # 처리 시작 전 대기 시간
            yield env.timeout(size)
        state["work"] += size             # 끝난 작업의 처리 시간 합(검증용)
        tick(-1)

    for a, s in jobs:
        env.process(job(a, s))
    env.run(until=HORIZON)
    tick(0)
    return st.mean(waits), state["area"] / (HORIZON - WARM), state

def ci(x):
    """20회 반복의 평균과 95% 신뢰구간 반폭."""
    m = np.mean(x)
    h = stats.t.ppf(0.975, len(x) - 1) * st.stdev(x) / math.sqrt(len(x))
    return m, h

def sjf_theory(mu):
    """비선점 SJF의 이론 대기 시간(Phipps/Schrage 공식, 지수분포 작업 크기)을 수치 적분으로 구합니다."""
    num = LAM * 2 / mu**2 / 2             # lambda * E[S^2] / 2
    f = lambda x: mu * math.exp(-mu * x) / (1 - LAM * (1 / mu - (x + 1 / mu) * math.exp(-mu * x))) ** 2
    return num * integrate.quad(f, 0, np.inf)[0]

# %% [markdown]
# ## 결과
# 값은 20회 반복의 평균과 95% 신뢰구간 반폭입니다. 시간 단위는 시간(hour)입니다.
#
# 가동률 0.5: FIFO 평균 대기 시간 Wq는 0.503 +- 0.007시간, 닫힌 식 값은 0.500입니다. 시스템 안 평균 작업 수 L은 1.005 +- 0.009, 닫힌 식 값은 1.000입니다. Little's law로 계산한 lambda x (Wq + 1/mu)는 1.003입니다.
#
# 가동률 0.8: Wq는 3.152 +- 0.076시간, 닫힌 식은 3.200입니다. L은 3.948 +- 0.082, 닫힌 식은 4.000입니다. Little's law 값은 3.952입니다.
#
# 가동률 0.95: Wq는 18.737 +- 2.202시간, 닫힌 식은 18.050입니다. L은 19.714 +- 2.244, 닫힌 식은 19.000입니다. Little's law 값은 19.687입니다.
#
# 가동률이 0.5에서 0.95로 오르면 Wq는 0.503시간에서 18.737시간으로 늘어납니다. 설비를 거의 꽉 채우면 대기가 급격히 길어진다는 뜻입니다.
#
# SJF의 평균 대기 시간(Wq)은 가동률 0.5에서 0.358 +- 0.004시간(이론값 0.356), 0.8에서 1.486 +- 0.021시간(이론값 1.506), 0.95에서 5.085 +- 0.394시간(이론값 5.001)입니다. 같은 작업에서 FIFO 대기 시간을 뺀 짝지은 차이(paired difference)는 0.144 +- 0.004, 1.666 +- 0.056, 13.652 +- 1.812시간입니다. 평균 대기 시간은 FIFO 대비 29%, 53%, 73% 줄었습니다(이 백분율은 위 값에서 다시 계산해 확인했습니다. 0.358/0.503, 1.486/3.152, 5.085/18.737).
#
# 아래 셀이 세 가동률을 모두 돌립니다. 약 1분 걸립니다.

# %%
results, summary = {}, {}
for rho in (0.5, 0.8, 0.95):
    mu = LAM / rho
    res = {"FIFO": [], "SJF": []}
    for r in range(REPS):
        jobs = make_jobs(random.Random(1000 * r + int(100 * rho)), mu)   # 반복마다 다른 씨앗
        for rule in res:
            res[rule].append(simulate(jobs, rule))                       # 같은 작업을 두 규칙에 줍니다
    results[rho] = res

    Wq_t, L_t = rho / (mu - LAM), rho / (1 - rho)                        # 닫힌 식
    wq, wqh = ci([w for w, _, _ in res["FIFO"]])
    L, Lh = ci([l for _, l, _ in res["FIFO"]])
    print(f"rho={rho}: FIFO Wq sim {wq:.3f}+- {wqh:.3f} theory {Wq_t:.3f} | L sim {L:.3f}+- {Lh:.3f} theory {L_t:.3f}"
          f" | Little lam*(Wq+1/mu) = {LAM*(wq+1/mu):.3f}")
    d = [a[0] - b[0] for a, b in zip(res["FIFO"], res["SJF"])]
    dm, dh = ci(d)
    sj, sjh = ci([w for w, _, _ in res["SJF"]])
    sj_t = sjf_theory(mu)
    print(f"        SJF  Wq sim {sj:.3f}+- {sjh:.3f} theory {sj_t:.3f} | FIFO-SJF paired diff {dm:.3f}+- {dh:.3f}")
    summary[rho] = dict(mu=mu, wq=wq, wqh=wqh, Wq_t=Wq_t, L=L, Lh=Lh, L_t=L_t, sj=sj, sjh=sjh, sj_t=sj_t)

# %% [markdown]
# ## 검증
# - 닫힌 식: 여섯 개의 이론값(Wq 세 개, L 세 개)이 모두 95% 구간 안에 있습니다.
# - Little's law: 시간으로 센 L과 작업별로 센 lambda x W가 0.03 이내로 일치합니다(예: 0.8에서 3.948 대 3.952).
# - SJF 이론: Phipps/Schrage의 비선점 M/G/1 공식을 scipy로 수치 적분한 값과 비교했습니다. 0.5와 0.95에서는 구간 안입니다. 0.8에서는 이론값이 시뮬레이션보다 0.020 높으며, 반폭의 0.96배라 구간 안입니다.
#
# 위 출력의 "sim", "theory", "Little" 값이 그 비교입니다.
#
# 아래 셀은 이 비교와 두 가지 추가 확인(씨앗 재현, 보존 계수)을 `PASS`/`FAIL` 한 줄씩으로 찍습니다. 규칙은 줄에 적혀 있고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.
# - 닫힌 식: 가동률마다 FIFO의 Wq와 L의 시뮬레이션 평균이 닫힌 식 값에서 95% 구간 반폭 이내입니다. SJF의 Wq도 Phipps/Schrage 값에서 구간 반폭 이내입니다.
# - Little's law: 가동률마다 시간으로 센 L과 $\lambda(W_q + 1/\mu)$의 차이가 0.03 이하입니다.
# - 씨앗 재현: 같은 씨앗으로 첫 번째 반복을 다시 돌리면 Wq와 L이 비트까지 같습니다(허용오차 0).
# - 보존 계수: 들어온 작업 수가 입력 목록에서 센 수와 같고, 나간 작업이 들어온 작업을 넘지 않으며, 끝난 작업의 처리 시간 합이 시뮬레이션 시간 50,000 이하이고, 두 규칙이 같은 작업을 받았습니다.

# %% [markdown]
# ## 한계
# - 평균 대기 시간만 봤습니다. SJF는 긴 작업을 뒤로 미룹니다. 긴 작업이 오래 기다리거나 굶을(starvation) 수 있으며, 평균은 이를 가립니다. 이 예제는 분포의 꼬리(tail)를 보고하지 않았고, 굶는 현상도 시뮬레이션하지 않았습니다.
# - SJF는 작업 크기를 미리 알아야 합니다.
# - 가동률 0.95는 구간이 넓습니다. 반폭이 평균의 약 12%입니다(2.202/18.737). 가동률이 높을수록 더 길고 많은 반복이 필요합니다.
# - 작업 크기가 지수분포라고 가정했습니다. SJF의 이득은 작업 크기의 편차에 따라 달라집니다.
# - 50,000시간 끝에 아직 대기 중인 작업은 버렸습니다. 대기 시간이 아주 조금 낮게 나올 수 있습니다.
# - 설비는 한 대입니다. 여러 설비로 이어진 라인, 고장, 재진입은 다루지 않았습니다.
#
# ## 교육자료
# - 제목: "Markov Processes and Queues", MIT 2.853/2.854 Introduction to Manufacturing Systems. 저자: Stanley B. Gershwin(MIT), 2016년 가을, 대학원 수준.
# - URL: https://ocw.mit.edu/courses/2-854-introduction-to-manufacturing-systems-fall-2016/5d3e9532c2ff6e156d48e41f9bd9576f_MIT2_854F16_Queueing.pdf
# - 라이선스: OCW 과정 페이지 하단에서 CC BY-NC-SA 4.0으로 연결됩니다(https://creativecommons.org/licenses/by-nc-sa/4.0/). 슬라이드에는 "Copyright c 2016 Stanley B. Gershwin"이 있습니다. 제3자 자료 제외 표시는 이 PDF에서 찾지 못했습니다.
# - 가르치는 부분: 61-72쪽. 61쪽 M/M/1 정의와 가동률, 62-67쪽 상태 변화 균형식, 68쪽 Little's law, 69쪽 가동률 0.9의 수치 예, 71-72쪽 도착률에 따른 대기 시간.
# - 인용:
#   1. "True for most systems of practical interest (not just M/M/1)." (68쪽)
#   2. "If λ < µ, system is stable and waiting time remains bounded." (71쪽)
#   3. "If λ > µ, waiting time grows over time." (71쪽)
# - 보조 자료 1: 같은 과정의 3쪽 노트 "M/M/1 Queue", https://ocw.mit.edu/courses/2-854-introduction-to-manufacturing-systems-fall-2016/927056a1af54772a587fd84ad4951e71_MIT2_854F16_Mm1Queue.pdf. 같은 라이선스 문구. 1-2쪽에서 Ls, Ws, Wq, Lq를 유도합니다. 인용: "Ws = Wq + average service time"
# - 보조 자료 2: 같은 과정의 "Simulation" 슬라이드(42쪽), 15-17쪽 "Discrete Event Simulation", https://ocw.mit.edu/courses/2-854-introduction-to-manufacturing-systems-fall-2016/0dc16a918eabd3f47e3f6d573485dccf_MIT2_854F16_Simulation.pdf. 저작권 표기 2009. 8쪽은 제3자 슬라이드이므로 쓰지 않습니다. 인용: "Advance the clock to the time of the first event on the list."
# - 우선순위 규칙(SPT, LPT)은 위 강의에서 다루지 않습니다. 이 부분은 Lenstra, Shmoys 등의 "Elements of Scheduling" 14.2.1절(장 내 3쪽, arXiv PDF 271쪽, https://arxiv.org/pdf/2001.06005)이 맡습니다. 읽기는 무료이며 CC 라이선스가 아닙니다. 인용: "simple rules like shortest processing time (SPT), longest processing time (LPT), longest remaining processing time (LRPT)"
# - SimPy 문서: https://simpy.readthedocs.io/en/latest/

# %%
TOL_LITTLE = 0.03                         # |L - lambda x W| 허용치(작업 수)
failed = []


def check(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name}")
    if not ok:
        failed.append(name)


for rho, v in summary.items():
    tag = f"rho={rho}"
    check(f"{tag} FIFO Wq closed form inside the 95 % interval", abs(v["wq"] - v["Wq_t"]) <= v["wqh"])
    check(f"{tag} FIFO L closed form inside the 95 % interval", abs(v["L"] - v["L_t"]) <= v["Lh"])
    check(f"{tag} Little: |L - lam*(Wq + 1/mu)| <= {TOL_LITTLE:g}", abs(v["L"] - LAM * (v["wq"] + 1 / v["mu"])) <= TOL_LITTLE)
    check(f"{tag} SJF Wq Phipps/Schrage value inside the 95 % interval", abs(v["sj"] - v["sj_t"]) <= v["sjh"])
    # 같은 씨앗은 같은 반복을 다시 만듭니다
    again = simulate(make_jobs(random.Random(int(100 * rho)), v["mu"]), "FIFO")
    first = results[rho]["FIFO"][0]
    check(f"{tag} seed reproducibility, replication 1 re-run (exact)", again[0] == first[0] and again[1] == first[1])
    # 보존 계수
    n_in = sum(1 for a, _ in make_jobs(random.Random(int(100 * rho)), v["mu"]) if a <= HORIZON)
    ok = all(s["arrived"] == n_in and s["arrived"] - s["departed"] >= 0 and s["work"] <= HORIZON
             for s in (first[2], results[rho]["SJF"][0][2]))
    check(f"{tag} conservation: arrivals = departures + in system, work <= horizon, same jobs in both rules", ok)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 해석
# 닫힌 식이 시뮬레이션과 맞고(여섯 값 모두 구간 안), Little's law가 성립하므로 시뮬레이션 코드는 믿고 쓸 수 있는 상태입니다. 그 위에서 읽을 내용은 두 가지입니다. 가동률이 0.5에서 0.95로 오르면 대기 시간이 0.503시간에서 18.737시간으로 늘어, 설비를 꽉 채우는 운영은 대기로 비용을 치릅니다. 같은 작업을 두 규칙에 주면 SJF가 평균 대기를 29%, 53%, 73% 줄입니다. 다만 평균만 본 것이며, 긴 작업의 대기는 이 예제에서 보지 않았습니다.
