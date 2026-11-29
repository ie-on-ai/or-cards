# VERIFY - card 14, network flow
Versions: Python 3.12.12, discopt 0.12.0, OR-Tools 9.15.6755, NetworkX 3.7, NumPy 2.5.4, HiGHS 1.16.0. Synthetic numbers.
Cost matrix: `np.random.default_rng(7).integers(10, 60, (6, 6))`.

| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) OR-Tools assignment, 6x6: job->machine, total | [4,2,1,5,3,0], 154 | brute force | - |
| (a) brute force over all 720 permutations | [4,2,1,5,3,0], 154 | same | pass |
| (b) OR-Tools min-cost flow (2 stockers, 3 lines, lane caps) | cost 350; flows 0->2:20, 0->4:20, 1->3:30 | NetworkX network simplex | - |
| (b) NetworkX `min_cost_flow_cost` | 350 | 350 | pass |
| (b) hand: 0->2 20x4 + 0->4 20x9 + 1->3 30x3 | 80+180+90 = 350 | 350 | pass |
| (c) NetworkX Dijkstra S->D | S-B-F-D, 20 | brute force | - |
| (c) cheapest of all simple paths | S-B-F-D, 20 | same | pass |
| (c) OR-Tools min-cost flow, 1 unit, both directions per edge | 20 | 20 | pass |

Result: **PASS**. The brute force on (a) is 720 = 6! permutations; it only scales to about 10 jobs, which is the point of the card.
Note: the (b) check uses a second solver, not a proof of optimality; the hand sum only confirms the cost of the printed plan.
Integer costs are required by OR-Tools; the LP-integrality statement (whole-number answers) is true here but was not tested separately.

## Current checks (discopt models; 검증 section of `model.py` and the notebook)
Assignment, transport and shortest path are each written in discopt as an LP (rows `job_j`, `machine_k`, `balance_u`) and
solved by discopt's own call; the OR-Tools, NetworkX and brute-force rows above stay as independent checks. discopt and
HiGHS calls have a time limit of 60 s (HiGHS has no memory option); the OR-Tools assignment and min-cost flow have no
time option (polynomial, tiny). A status other than optimal prints `ERROR ...` and exits 1. The run ends with 21 lines
`PASS <check> (tol 1e-9)` (the two path checks use the rule "same node sequence"; `FAIL` and exit 1 otherwise, checked once
with the tolerance set to -1). They compare the totals and every variable: all 36 assignment cells, the 6 arc flows and
the 18 path arcs, against OR-Tools, brute force, NetworkX and Dijkstra, and the exported `.mps` of each model read and
solved by HiGHS (highspy). Further lines: the LP values are 0 or 1 in every cell, and the flows stay within capacity and
balance at every node.
