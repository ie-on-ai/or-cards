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
# # 카드 4. Job-shop 스케줄링 (OR-Tools CP-SAT)
#
# 이 노트북은 요약(`summaries/04.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 작은 예제의 숫자는 이 예제를 위해 만든 합성 값이며 실제 데이터가 아닙니다.
#
# ## 문제
# 주문, 설비, 납기가 서로 부딪힙니다. 어떤 작업을 어느 설비에, 언제 넣을지가 결정 사항입니다. 작업마다 거치는 설비 순서가 다르면 한 설비 앞에 작업이 몰리고, 다른 설비는 놉니다. 설비 점검 시간이 끼면 전체 완료 시각이 얼마나 밀리는지 미리 알아야 합니다. 이 계산을 손으로 하면 경우의 수가 너무 많습니다.

# %% [markdown]
# ## 모델
# - 결정 변수: 작업의 각 공정(operation)이 시작하는 시각.
# - 목적: makespan(모든 작업이 끝나는 시각)을 최소화.
# - 제약: (1) 한 작업의 공정은 정해진 순서대로 진행. (2) 한 설비는 한 번에 한 공정만 처리(no-overlap). (3) 점검 구간에는 그 설비를 쓸 수 없음.
# - OR 분류: constraint programming(CP). 공정은 시작 시각과 길이를 가진 구간(interval)으로 쓰고, 설비마다 no-overlap 제약을 겁니다.
#
# 예제는 두 가지입니다.
# - ft06: Fisher와 Thompson의 6 job x 6 machine 고전 문제(공정 36개). 데이터는 OR-Library의 jobshop1.txt입니다.
# - 작은 예제(toy): 4 job x 3 machine, 공정 12개. 이 예제를 위해 직접 만든 합성 데이터이며, 공개된 표준 문제가 아닙니다. 공정은 (설비 번호, 시간) 순서로 다음과 같습니다. 설비 번호는 0부터 셉니다.
#   - J0: (0, 3시간), (1, 2시간), (2, 2시간)
#   - J1: (0, 2시간), (2, 1시간), (1, 4시간)
#   - J2: (1, 4시간), (2, 3시간), (0, 1시간)
#   - J3: (2, 3시간), (0, 2시간), (1, 2시간)
# - 점검 시나리오: 설비 1이 4시 시점부터 3시간 멈춥니다(4시부터 7시까지 사용 불가).
#
# ### 입력 자료
# ft06: 작업(행)마다 (설비 번호, 시간) 순서입니다. 시간의 단위는 데이터 출처가 정하지 않았습니다.
#
# | 작업 | 공정 1 | 공정 2 | 공정 3 | 공정 4 | 공정 5 | 공정 6 |
# |---|---|---|---|---|---|---|
# | J0 | (2, 1) | (0, 3) | (1, 6) | (3, 7) | (5, 3) | (4, 6) |
# | J1 | (1, 8) | (2, 5) | (4, 10) | (5, 10) | (0, 10) | (3, 4) |
# | J2 | (2, 5) | (3, 4) | (5, 8) | (0, 9) | (1, 1) | (4, 7) |
# | J3 | (1, 5) | (0, 5) | (2, 5) | (3, 3) | (4, 8) | (5, 9) |
# | J4 | (2, 9) | (1, 3) | (4, 5) | (5, 4) | (0, 3) | (3, 1) |
# | J5 | (1, 3) | (3, 3) | (5, 9) | (0, 10) | (4, 4) | (2, 1) |
#
# 작은 예제(toy)의 공정 (설비 번호, 시간(h))은 위 목록과 같고, 점검은 설비 1이 시각 4(h)부터 길이 3(h)입니다.
#
# ### 수식
# $$
# \begin{aligned}
# \min\quad & C_{\max} && \text{(makespan)} \\
# \text{s.t.}\quad & C_{\max} = \max_{j} \left( s_{j,n_j} + d_{j,n_j} \right) && \text{(makespan)} \\
# & s_{j,k} \ge s_{j,k-1} + d_{j,k-1} && \forall\, j,\ k = 2, \dots, n_j \quad \text{(precedence)} \\
# & s_{jk} + d_{jk} \le s_{j'k'} \ \lor\ s_{j'k'} + d_{j'k'} \le s_{jk} && \forall\, (j,k) \ne (j',k') \text{ with } \mu_{jk} = \mu_{j'k'} \quad \text{(no\_overlap)} \\
# & s_{jk} + d_{jk} \le a \ \lor\ s_{jk} \ge a + \ell && \forall\, (j,k) \text{ with } \mu_{jk} = m_0 \quad \text{(maintenance)} \\
# & s_{jk} \in \{0, \dots, T\} && \forall\, j, k \quad \text{(domain)}
# \end{aligned}
# $$
#
# 여기서 $j$는 작업, $k$는 작업 안의 공정 번호, $n_j$는 작업 $j$의 공정 수입니다. $\mu_{jk}$는 공정의 설비 번호, $d_{jk}$는 공정 시간(h), $a$와 $\ell$은 점검의 시작 시각과 길이(h), $m_0$는 점검하는 설비, $T$는 시간 상한(모든 공정 시간의 합에 점검 길이를 더한 값)입니다. $s_{jk}$는 결정 변수로 공정의 시작 시각(h), $C_{\max}$는 makespan입니다. 설비 한 대 안의 공정 쌍마다 한쪽이 먼저 끝나야 한다는 "또는" 조건이 no-overlap이고, CP-SAT는 이를 구간(interval)과 `add_no_overlap` 제약으로 직접 다룹니다. 제약 이름은 아래 코드의 주석 이름과 같습니다. 이 모델은 대수식이 아니라 구간 제약이므로 big-M MILP로 다시 쓰지 않고 CP-SAT 코드를 그대로 둡니다.
#
# 도구: OR-Tools CP-SAT 9.15.6755, Python 3.12.12. 라이선스는 Apache-2.0입니다(작성 때의 solver 조사 기준). API 참고: 9.15의 Python API는 snake_case입니다(`new_int_var`, `add_no_overlap`, `new_fixed_size_interval_var`). 예전 camelCase 예제는 그대로 돌지 않을 수 있습니다. 점검 구간은 설비의 no-overlap 안에 고정 길이 구간으로 넣었습니다. 8 worker로 돌렸습니다.

# %%
import sys

from ortools.sat.python import cp_model

# 한 작업(job)은 (설비 번호, 시간)의 순서 목록입니다. ft06은 OR-Library의 데이터입니다.
FT06 = [[(2,1),(0,3),(1,6),(3,7),(5,3),(4,6)], [(1,8),(2,5),(4,10),(5,10),(0,10),(3,4)],
        [(2,5),(3,4),(5,8),(0,9),(1,1),(4,7)], [(1,5),(0,5),(2,5),(3,3),(4,8),(5,9)],
        [(2,9),(1,3),(4,5),(5,4),(0,3),(3,1)], [(1,3),(3,3),(5,9),(0,10),(4,4),(2,1)]]
# 직접 만든 작은 예제: 4 job x 3 machine
TOY = [[(0,3),(1,2),(2,2)], [(0,2),(2,1),(1,4)], [(1,4),(2,3),(0,1)], [(2,3),(0,2),(1,2)]]
# 점검: (설비 번호, 시작 시각, 멈추는 시간) = 설비 1이 4시부터 3시간 멈춤
WINDOW = (1, 4, 3)
LIMIT, MEMORY_MB = 60.0, 4000        # CP-SAT 시간 한도(초)와 메모리 한도(MB). 카드 규모에서는 1초 미만입니다.

# %% [markdown]
# ## 풀기
# 공정마다 시작 시각 변수와 구간(interval)을 만들고, 한 작업의 공정은 순서대로 잇습니다. 설비마다 no-overlap을 걸고, 점검은 그 설비 안에 고정 길이 구간으로 넣습니다. 목적은 makespan 최소화입니다.

# %%
def solve(jobs, window=None, workers=8):
    m = cp_model.CpModel()
    horizon = sum(d for j in jobs for _, d in j) + (window[2] if window else 0)
    start, per_machine = {}, {}
    for j, ops in enumerate(jobs):
        for k, (mach, d) in enumerate(ops):
            s = m.new_int_var(0, horizon, f"s{j}_{k}")            # 이 공정이 시작하는 시각
            start[j, k] = s
            iv = m.new_interval_var(s, d, s + d, f"i{j}_{k}")
            per_machine.setdefault(mach, []).append(iv)
            if k:                                                  # 한 작업의 공정은 정해진 순서대로
                m.add(s >= start[j, k - 1] + ops[k - 1][1])
    if window:                                                     # 점검 = 고정된 막힘 구간
        per_machine[window[0]].append(m.new_fixed_size_interval_var(window[1], window[2], "pm"))
    for ivl in per_machine.values():
        m.add_no_overlap(ivl)                                      # 설비는 한 번에 한 공정만
    mk = m.new_int_var(0, horizon, "makespan")
    m.add_max_equality(mk, [start[j, len(o) - 1] + o[-1][1] for j, o in enumerate(jobs)])
    m.minimize(mk)                                                 # 모두 최대한 빨리 끝내기
    sv = cp_model.CpSolver()
    sv.parameters.num_workers = workers
    sv.parameters.max_time_in_seconds = LIMIT          # 시간 한도: 한도에 걸린 실행은 결과로 찍지 않습니다
    sv.parameters.max_memory_in_mb = MEMORY_MB         # 메모리 한도
    st = sv.solve(m)
    if sv.status_name(st) != "OPTIMAL":
        print(f"ERROR: CP-SAT ended {sv.status_name(st)} (limits {LIMIT:g} s, {MEMORY_MB} MB); no result is printed")
        sys.exit(1)
    sched = {key: sv.value(v) for key, v in start.items()}
    return sv.status_name(st), int(sv.objective_value), sv.best_objective_bound, sched

status, makespan, bound, sched = solve(FT06)
print(f"ft06: {status}, makespan = {makespan}, 하한(bound) = {bound:g}")

# %% [markdown]
# ## 결과
# ft06의 최적 makespan은 55입니다. 하한(bound)도 55이므로 최적임이 증명된 값입니다.
#
# 작은 예제의 최적 makespan은 점검이 없을 때 12시간입니다. 설비 1이 4시부터 3시간 멈추면 최적 makespan은 15시간입니다. 점검이 완료 시각을 3시간 늦춥니다(15 빼기 12, 직접 계산).
#
# 점검이 없을 때 첫 번째 일정의 시작 시각은 J1.0, J2.0, J3.0이 0시, J0.0이 2시입니다. 점검이 있을 때 J0.1은 8시에서 7시로 당겨지고, J1.2는 4시에서 9시로 미뤄집니다. J3.2는 10시에서 13시로 미뤄집니다. 최적 일정은 하나로 정해지지 않을 수 있으므로, 일정 자체보다 makespan 값이 의미 있는 결과입니다.

# %%
free = solve(TOY)
down = solve(TOY, WINDOW)
print(f"작은 예제, 점검 없음: {free[0]}, makespan = {free[1]}")
print(f"작은 예제, 설비 1이 4시부터 3시간 멈춤: {down[0]}, makespan = {down[1]}")
print(f"점검이 늦추는 시간 = {down[1]} - {free[1]} = {down[1] - free[1]}")

# 요약이 말한 공정만 시작 시각을 봅니다 (이름은 J<작업>.<공정>)
for name in ("J1.0", "J2.0", "J3.0", "J0.0", "J0.1", "J1.2", "J3.2"):
    j, k = int(name[1]), int(name[3])
    print(f"  {name}: 점검 없음 {free[3][j, k]}시, 점검 있음 {down[3][j, k]}시")

# %% [markdown]
# ## 직접 바꿔 보기
# 아래 셀은 점검 시나리오를 바꿔 다시 풉니다. 기본값은 설비 1이 4시부터 3시간 멈추는 경우이고, 최적 makespan 15가 나옵니다. `machine`, `begin`, `length`를 바꿔 보세요.

# %%
machine, begin, length = 1, 4, 3        # 멈추는 설비 번호, 멈추는 시각, 멈추는 시간
what_if = solve(TOY, (machine, begin, length))
print(f"설비 {machine}이 {begin}시부터 {length}시간 멈추면 {what_if[0]}, makespan = {what_if[1]}")

# %% [markdown]
# ## 검증
# 세 방법으로 확인했습니다.
# - ft06: 공개된 최적값 55와 같습니다. Weise의 jsspInstancesAndResults 표에서 하한과 최선 알려진 값이 모두 55입니다. OR-Library 페이지는 최적값을 적지 않으므로 55의 출처는 Weise 표입니다.
# - 작은 예제: 설비 3대의 모든 작업 순서 조합 (4!)^3 = 13,824가지를 전부 시험했습니다. 그중 교착(deadlock) 없는 조합은 1,860가지였습니다. 최적은 점검 없을 때 12, 점검 있을 때 15로 CP-SAT와 일치합니다.
# - 별도 feasibility 검사 코드: 작업 내 순서, 설비 겹침 없음, 점검 구간 준수를 확인했고 makespan 55, 12, 15를 다시 얻었습니다.

# %%
import itertools

def check(jobs, sched, window=None):
    """CP-SAT과 무관한 feasibility 검사: 작업 내 순서, 설비 겹침 없음, 점검 구간 준수. (통과 여부, 다시 계산한 makespan)"""
    ok = True
    for j, ops in enumerate(jobs):
        for k in range(1, len(ops)):
            ok &= sched[j, k] >= sched[j, k - 1] + ops[k - 1][1]
    for mach in {mm for o in jobs for mm, _ in o}:
        ivs = sorted((sched[j, k], sched[j, k] + d) for j, o in enumerate(jobs)
                     for k, (mm, d) in enumerate(o) if mm == mach)
        if window and mach == window[0]:
            ivs = sorted(ivs + [(window[1], window[1] + window[2])])
        ok &= all(a[1] <= b[0] for a, b in zip(ivs, ivs[1:]))
    return bool(ok), max(sched[j, len(o) - 1] + o[-1][1] for j, o in enumerate(jobs))


chk = (check(FT06, sched), check(TOY, free[3]), check(TOY, down[3], WINDOW))
print("feasibility 검사로 다시 얻은 makespan:", chk[0][1], chk[1][1], chk[2][1])

# %%
def brute_force(jobs, window=None):
    """설비마다 작업 순서를 모두 시험하고, 각 조합을 가장 이른 시작 시각으로 풀어 봅니다."""
    machines = sorted({mm for o in jobs for mm, _ in o})
    ops_on = {mm: [(j, k) for j, o in enumerate(jobs) for k, (m2, _) in enumerate(o) if m2 == mm]
              for mm in machines}
    best, tried, feasible = None, 0, 0
    for orders in itertools.product(*[itertools.permutations(ops_on[mm]) for mm in machines]):
        tried += 1
        free_at = {mm: 0 for mm in machines}; pos = {mm: 0 for mm in machines}
        nxt = [0] * len(jobs); jt = [0] * len(jobs); done = 0
        total = sum(len(o) for o in jobs); progress = True
        ordmap = dict(zip(machines, orders))
        while done < total and progress:
            progress = False
            for mm in machines:
                if pos[mm] == len(ordmap[mm]):
                    continue
                j, k = ordmap[mm][pos[mm]]
                if nxt[j] != k:
                    continue                          # 같은 작업의 앞 공정이 아직 안 끝남
                d = jobs[j][k][1]
                s = max(free_at[mm], jt[j])
                if window and mm == window[0] and s < window[1] + window[2] and s + d > window[1]:
                    s = window[1] + window[2]         # 점검과 겹치면 점검이 끝날 때까지 기다림
                free_at[mm] = jt[j] = s + d
                pos[mm] += 1; nxt[j] += 1; done += 1; progress = True
        if done < total:
            continue                                  # 설비 순서가 작업 순서와 모순: 교착(deadlock)
        feasible += 1
        mk = max(jt)
        if best is None or mk < best:
            best = mk
    return best, tried, feasible

brute = {}
for label, w, cpsat in (("점검 없음", None, free), ("점검 있음", WINDOW, down)):
    best, tried, feasible = brute_force(TOY, w)
    brute[label] = best
    print(f"{label}: 전수 탐색 {tried:,}가지 중 교착 없는 조합 {feasible:,}가지, 최적 = {best}, CP-SAT = {cpsat[1]}")

# %% [markdown]
# ## 검증 결과
# 모든 비교는 정수 시각의 정확한 비교입니다(허용오차 없음). 검사마다 `PASS 이름 (규칙)` 한 줄을 찍고, 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다.

# %%
PUBLISHED_FT06 = 55         # Weise, jsspInstancesAndResults: ft06의 하한과 최선 알려진 값
failed = []


def verify(name, ok):
    print(f"{'PASS' if ok else 'FAIL'} {name} (exact, integer times)")
    if not ok:
        failed.append(name)


verify("ft06: CP-SAT proved the optimum (bound = makespan)", bound == makespan)
verify(f"ft06: makespan = published optimum {PUBLISHED_FT06}", makespan == PUBLISHED_FT06)
verify("ft06: schedule keeps job order and machine no-overlap, every operation", chk[0][0])
verify("ft06: makespan recomputed from the schedule = solver makespan", chk[0][1] == makespan)
for (label, res, c, key) in (("no maintenance", free, chk[1], "점검 없음"), ("maintenance m1 [4,7)", down, chk[2], "점검 있음")):
    verify(f"toy {label}: CP-SAT proved the optimum (bound = makespan)", res[2] == res[1])
    verify(f"toy {label}: makespan = brute force over (4!)^3 machine orders", res[1] == brute[key])
    verify(f"toy {label}: schedule keeps job order and no-overlap (and the maintenance window where there is one), every operation", c[0])
    verify(f"toy {label}: makespan recomputed from the schedule = solver makespan", c[1] == res[1])
verify("toy: maintenance delays the makespan by 15 - 12 hours", down[1] - free[1] == 3)
if failed:
    print(f"{len(failed)} check(s) failed")
    sys.exit(1)

# %% [markdown]
# ## 한계
# - ft06은 쉬운 문제입니다. 큰 문제의 속도는 이 예제로 알 수 없습니다. 큰 문제에 휴리스틱이나 분해가 필요하다는 점은 이 예제에서 시험하지 않았습니다.
# - 작은 예제의 전수 탐색은 검증용입니다. 규모가 커지면 쓸 수 없습니다.
# - 반도체 공장 같은 현장은 재진입 흐름, 셋업(setup), 배치(batch)가 있습니다. 이 모델에는 없습니다.
# - 납기 지연(lateness) 목적은 다루지 않았고 makespan만 다뤘습니다.
# - 점검은 시각이 고정된 한 구간뿐입니다. 고장처럼 예측 못 하는 중단은 다루지 않습니다.
#
# ## 벤치마크 문장
# Mittelmann 벤치마크(plato.asu.edu/bench.html, 2026-11-14 확인)는 크고 어려운 문제를 푸는 속도를 비교하며, 이 예제 크기에서는 도구 사이 차이가 없습니다. 이 페이지에는 CP-SAT를 비교하는 제약 계획법 항목이 보이지 않았습니다(메뉴에 "Constraint Prog" 링크만 있고, 벤치마크 목록에는 없었습니다). 그러므로 CP-SAT의 순위는 이 페이지에서 알 수 없습니다.
#
# ## 교육자료
# - 제목: "Elements of Scheduling", 14장 "Job Shops". 저자: Johann L. Hurink, Jan Karel Lenstra, David B. Shmoys(책 전체는 Lenstra와 Shmoys).
# - URL: https://arxiv.org/pdf/2001.06005 (초록 https://arxiv.org/abs/2001.06005). 2020년 1월 arXiv 제출.
# - 라이선스: 읽기는 무료입니다. 초록 페이지에 "view license" 링크만 있고 CC 라이선스가 아닙니다. 링크로 안내하고 본문은 복사하지 않습니다. 라이선스 세부는 확인하지 못했습니다.
# - 가르치는 부분: 14.1절 "The disjunctive graph model for J||Cmax"(장 내 1-2쪽, arXiv PDF 269-270쪽, 그림 14.1). 14.2.1절 "Constructive methods"는 장 내 3쪽부터입니다. 이 장은 그래프에 익숙한 독자를 위한 글이며, 계산 예가 적고 CP나 solver 내용은 없습니다.
# - 인용:
#   1. "Each machine can process at most one operation at a time."
#   2. "the arcs represent the job precedence constraints, and the edges represent the machine capacity constraints."
#   3. "A schedule is obtained by orienting all of the edges."
# - 보조 자료(도구 튜토리얼, 대체용): Dominik Krupke(TU Braunschweig), CP-SAT Primer, https://d-krupke.github.io/cpsat-primer/advanced_modelling.html 의 "Scheduling and Packing with Intervals". GitHub README에 "This tutorial can be freely used under CC-BY 4.0"라고 적혀 있습니다(HTML 페이지에서는 라이선스 문구를 찾지 못했습니다). no-overlap 표현을 위한 것이며, job-shop makespan 예제는 없습니다. 인용: "add_no_overlap is used to prevent overlaps between intervals on a single dimension, e.g., time."
# - 도구 자체 페이지: OR-Tools job-shop 가이드 https://developers.google.com/optimization/scheduling/job_shop (교육자료가 아니라 도구 문서입니다).
# - ft06 자료: OR-Library http://people.brunel.ac.uk/~mastjjb/jeb/orlib/files/jobshop1.txt, 최적값 표 https://github.com/thomasWeise/jsspInstancesAndResults.
# - 위 자료 어디에도 ft06 인스턴스는 나오지 않습니다.
