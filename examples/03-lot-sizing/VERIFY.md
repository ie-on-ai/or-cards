# Card 3 verify: lot sizing with setups (discopt 0.12.0 model; HiGHS 1.16.0 and SCIP via pyscipopt 6.3.0; PuLP 4.2.0 as an independent formulation)
Data: synthetic. Demand [20,50,10,50,50,10,20,40], setup 100, holding 1 per unit-week. Numbers from `output.txt` (run.sh).

| check | result |
|---|---|
| HiGHS MIP (uncapacitated) | 480, plan [80,0,0,110,0,0,60,0], Optimal, gap 0 |
| SCIP (via PuLP SCIP_PY) cross-check | 480, same plan, Optimal |
| Wagner-Whitin DP (own code, `wagner_whitin`) | 480, same plan -> PASS |
| Naive "produce every week" | 800, which is 66.7 % above the optimum |
| Capacitated variant (90 units/week), HiGHS | 520 (gap 0) |
| Brute force over all 2^8 setup patterns, capacitated | 520 -> PASS (different plan, equal cost: alternative optimum) |
| LP relaxation bound, tight big-M / big-M = 1000 | 253.99 / 25.0 against true 480 (shows why bound quality matters) |

Result: PASS (MIP = DP, MIP = brute force; SCIP agrees). Optimality gap reported by HiGHS: 0.0 (requested 0).
Caveat: eight weeks is too small to say anything about the time limit/gap behaviour on larger models; the card should say so.

## Current checks (discopt model; 검증 section of `model.py` and the notebook)
The model is written in discopt (rows `balance_t`, `link_t`, binary `y`) and solved by discopt's own call with
`gap_tolerance=0`. The table above stays: its HiGHS and SCIP_PY rows are now the PuLP formulation, kept as an independent
check. Limits: 60 s on every solver call and 4000 MB for SCIP; HiGHS and discopt have no memory option. A status other
than optimal, or a MIP gap above 1e-9, prints `ERROR ...` and exits 1. The run ends with 27 `PASS` lines, 26 of them
`(tol 1e-9)` and one `(strictly greater)` for the naive rule (`FAIL` and exit 1 otherwise, checked once with the
tolerance set to -1):
- uncapacitated, every variable (x, I, y of all weeks): discopt against Wagner-Whitin, the exported `.mps` read by HiGHS
  (highspy) and by SCIP (pyscipopt), PuLP + HiGHS and PuLP + SCIP_PY; also the cost of each;
- capacitated: several plans have the same cost 520 (the table already notes that brute force finds a different one), so
  plans are not compared variable by variable. Each plan (discopt, brute force, the exported file in HiGHS and in SCIP,
  PuLP + HiGHS) must satisfy every constraint (balance, big-M link with M = capacity, x <= capacity, y binary), its cost is
  recomputed from the plan, and the costs are compared;
- both LP relaxations (253.992165 and 25.0): the exported relaxed model solved by HiGHS gives the same value, and each is
  at most the true optimum 480; the naive rule costs strictly more than the optimum.
