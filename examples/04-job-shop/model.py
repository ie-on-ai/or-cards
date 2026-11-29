"""Card 4: job-shop scheduling with OR-Tools CP-SAT.
(a) ft06, Fisher & Thompson 6x6 (OR-Library jobshop1.txt); published optimum 55.
(b) a 4-job x 3-machine toy with a maintenance window on one machine, checked by brute force.

Formulation (CP-SAT interval variables; s = start, d = duration, mu = machine, n_j = operations of job j):
    min   Cmax
    s.t.  Cmax >= s[j,n_j] + d[j,n_j]                                   for every job j        (makespan_j)
          s[j,k] >= s[j,k-1] + d[j,k-1]                                 for every job j, k >= 2 (precedence)
          s[j,k] + d[j,k] <= s[j',k']  or  s[j',k'] + d[j',k'] <= s[j,k]   same machine, every pair   (no_overlap)
          s[j,k] + d[j,k] <= a  or  s[j,k] >= a + l                    on the machine under maintenance (maintenance)
          s[j,k] in {0, ..., horizon}                                   (domain)
A 검증 section at the end prints one PASS or FAIL line per check; a FAIL, or a solver that does not prove the
optimum within its limits, exits non-zero. All times are integers, so every comparison is exact."""
import itertools, sys, time
from ortools.sat.python import cp_model

# a job = ordered list of (machine, duration). Data: OR-Library "ft06" (machine numbers 0-5).
FT06 = [[(2,1),(0,3),(1,6),(3,7),(5,3),(4,6)], [(1,8),(2,5),(4,10),(5,10),(0,10),(3,4)],
        [(2,5),(3,4),(5,8),(0,9),(1,1),(4,7)], [(1,5),(0,5),(2,5),(3,3),(4,8),(5,9)],
        [(2,9),(1,3),(4,5),(5,4),(0,3),(3,1)], [(1,3),(3,3),(5,9),(0,10),(4,4),(2,1)]]
TOY = [[(0,3),(1,2),(2,2)], [(0,2),(2,1),(1,4)], [(1,4),(2,3),(0,1)], [(2,3),(0,2),(1,2)]]
LIMIT, MEMORY_MB = 60.0, 4000     # CP-SAT time limit (s) and memory limit (MB); the card-size runs take well under a second
WINDOW = (1, 4, 3)          # machine 1 is down for maintenance from t=4 for 3 hours (blocks 4..7)

def solve(jobs, window=None, workers=8):
    m, horizon = cp_model.CpModel(), sum(d for j in jobs for _, d in j) + (window[2] if window else 0)
    start, ivs = {}, {}
    per_machine = {}
    for j, ops in enumerate(jobs):
        for k, (mach, d) in enumerate(ops):
            s = m.new_int_var(0, horizon, f"s{j}_{k}")                    # when this operation starts
            start[j, k] = s
            iv = m.new_interval_var(s, d, s + d, f"i{j}_{k}")
            per_machine.setdefault(mach, []).append(iv)
            if k: m.add(s >= start[j, k - 1] + ops[k - 1][1])             # steps of a job in order
    if window:                                                            # maintenance = fixed block
        per_machine[window[0]].append(m.new_fixed_size_interval_var(window[1], window[2], "pm"))
    for ivl in per_machine.values():
        m.add_no_overlap(ivl)                                             # one job at a time per machine
    mk = m.new_int_var(0, horizon, "makespan")
    m.add_max_equality(mk, [start[j, len(o) - 1] + o[-1][1] for j, o in enumerate(jobs)])
    m.minimize(mk)                                                        # finish everything asap
    sv = cp_model.CpSolver(); sv.parameters.num_workers = workers
    sv.parameters.max_time_in_seconds = LIMIT          # time limit; a run that hits it is not printed as a result
    sv.parameters.max_memory_in_mb = MEMORY_MB         # memory limit of CP-SAT
    t0 = time.perf_counter(); st = sv.solve(m); dt = time.perf_counter() - t0
    if sv.status_name(st) != "OPTIMAL":
        print(f"ERROR: CP-SAT ended {sv.status_name(st)} (limits {LIMIT:g} s, {MEMORY_MB} MB); no result is printed")
        sys.exit(1)
    sched = {key: sv.value(v) for key, v in start.items()}
    return sv.status_name(st), int(sv.objective_value), sv.best_objective_bound, dt, sched

def check(jobs, sched, window=None):
    """independent feasibility check of a schedule: order inside jobs, no overlap, window respected.
    Returns (ok, makespan recomputed from the schedule)."""
    ok = True
    for j, ops in enumerate(jobs):
        for k in range(1, len(ops)): ok &= sched[j, k] >= sched[j, k-1] + ops[k-1][1]
    for mach in {mm for o in jobs for mm, _ in o}:
        ivs = sorted((sched[j, k], sched[j, k] + d) for j, o in enumerate(jobs) for k, (mm, d) in enumerate(o) if mm == mach)
        if window and mach == window[0]: ivs = sorted(ivs + [(window[1], window[1] + window[2])])
        ok &= all(a[1] <= b[0] for a, b in zip(ivs, ivs[1:]))
    return bool(ok), max(sched[j, len(o)-1] + o[-1][1] for j, o in enumerate(jobs))

def brute_force(jobs, window=None):
    """try every job order on every machine ((4!)^3 combinations); decode each into earliest-start times."""
    machines = sorted({mm for o in jobs for mm, _ in o})
    ops_on = {mm: [(j, k) for j, o in enumerate(jobs) for k, (m2, _) in enumerate(o) if m2 == mm] for mm in machines}
    best = None
    for orders in itertools.product(*[itertools.permutations(ops_on[mm]) for mm in machines]):
        start = {}; free = {mm: 0 for mm in machines}; pos = {mm: 0 for mm in machines}
        nxt = [0] * len(jobs); jt = [0] * len(jobs); done = 0; total = sum(len(o) for o in jobs); progress = True
        ordmap = dict(zip(machines, orders))
        while done < total and progress:
            progress = False
            for mm in machines:
                if pos[mm] == len(ordmap[mm]): continue
                j, k = ordmap[mm][pos[mm]]
                if nxt[j] != k: continue                       # its job predecessor is not finished yet
                d = jobs[j][k][1]; s = max(free[mm], jt[j])
                if window and mm == window[0] and s < window[1] + window[2] and s + d > window[1]:
                    s = window[1] + window[2]                  # would hit maintenance: wait until it ends
                start[j, k] = s; free[mm] = jt[j] = s + d; pos[mm] += 1; nxt[j] += 1; done += 1; progress = True
        if done < total: continue                              # orders contradict job routes: deadlock, skip
        mk = max(jt)
        if best is None or mk < best: best = mk
    return best

if __name__ == "__main__":
    PUBLISHED_FT06 = 55         # Weise, jsspInstancesAndResults: lower bound and best known value of ft06
    failed = []
    def verify(name, ok):
        print(f"{'PASS' if ok else 'FAIL'} {name} (exact, integer times)")
        if not ok: failed.append(name)
    st, obj, bound, dt, sc = solve(FT06)
    ok_ft, mk_ft = check(FT06, sc)
    print(f"ft06: {st} makespan={obj} bound={bound} time={dt:.2f}s  published optimum=55  schedule check={mk_ft}")
    toy = []
    for w, label in ((None, "no maintenance"), (WINDOW, "maintenance m1 [4,7)")):
        st2, obj2, bound2, dt2, sc2 = solve(TOY, w); ok2, mk2 = check(TOY, sc2, w)
        t0 = time.perf_counter(); bf = brute_force(TOY, w); bt = time.perf_counter() - t0
        print(f"toy {label}: CP-SAT {st2} makespan={obj2} ({dt2:.3f}s)  brute force={bf} ({bt:.1f}s)  check={mk2}")
        print("   starts:", {f"J{j}.{k}": v for (j, k), v in sorted(sc2.items())})
        toy.append((label, obj2, bound2, ok2, mk2, bf))
    print("\n== 검증 ==")
    verify("ft06: CP-SAT proved the optimum (bound = makespan)", bound == obj)
    verify(f"ft06: makespan = published optimum {PUBLISHED_FT06}", obj == PUBLISHED_FT06)
    verify("ft06: schedule keeps job order and machine no-overlap, every operation", ok_ft)
    verify("ft06: makespan recomputed from the schedule = solver makespan", mk_ft == obj)
    for label, o, bd, okk, mk, bf in toy:
        verify(f"toy {label}: CP-SAT proved the optimum (bound = makespan)", bd == o)
        verify(f"toy {label}: makespan = brute force over (4!)^3 machine orders", o == bf)
        verify(f"toy {label}: schedule keeps job order and no-overlap (and the maintenance window where there is one), every operation", okk)
        verify(f"toy {label}: makespan recomputed from the schedule = solver makespan", mk == o)
    verify("toy: maintenance delays the makespan by 15 - 12 hours", toy[1][1] - toy[0][1] == 3)
    if failed:
        print(f"{len(failed)} check(s) failed"); sys.exit(1)
