# VERIFY - card 22, how far a shadow price stays valid, on the bumping-line kit (HiGHS ranging)
Versions: Python 3.12.12, discopt 0.12.0, highspy 1.16.0 (HiGHS 1.16.0), SciPy 1.18.1, NumPy 2.5.4 (all pinned in `requirements.txt`;
`uv run` installs nothing else). Data: the shared synthetic kit `../../kits/bumping-line/line.json` (every number
assumed), no download. Profit per lot and daily order ceilings are assumed in `model.py` (`PROFIT`, `ORDERS`).
Run: `run.sh` (a few dozen small LP solves).
Kit check: `python3 kits/bumping-line/check_kit.py` prints PASS (the kit is not changed by this card).

Model: max 110 CUP + 100 SNB + 200 RDL2 (lots/day) s.t. one row per kit tool group (13 rows, hours/day) and
0 <= lots <= orders (12, 8, 7). A product's hours per lot on a group add every visit of its route (RDL2: 6 stepper
visits, 3 cure-oven visits), the stepper's reticle setup (15 min x 0.5 per visit) and PM counted in wafers or kWh.
Hours per day = tools x 24 x MTBF/(MTBF+MTTR) minus PM counted in hours.

| Check | Method (shares code with `Highs.getRanging()`?) | Result | Pass |
|---|---|---|---|
| Coefficient table against the kit | `check_kit.utilisation` at 18 lots/day, mix 0.5/0.3/0.2 (kit's own code, not the LP) | all 13 groups equal, largest difference 0.0; PLB 86.4 % | pass |
| Dual LP, wafer line | SciPy `linprog` on min cap.y + orders.w, H^T y + w >= profit (no) | objective 2811.87 = primal; 13 prices equal to 0.0; order value w(SNB) = 4.6 | pass |
| Dual LP, panel line | same (no) | objective 3346.66 = primal; w = 73.11, 63.11, 0 | pass |
| RHS ranges by basis algebra, both lines | NumPy: basis = in-between products + slacks, ratio test (no) | EXP 21.87..47.2, PLB 21.19..27.18 (wafer); EXP 17.29..50.09 (panel); difference to HiGHS < 1e-6 | pass |
| Re-solve at both ends of every binding range, +-0.01 h | SciPy, four solves per end (no) | slope inside = shadow price at all 6 ends; outside 38.1/0 (EXP), 92.7/0 (PLB), 115.69/0 (panel EXP) | pass |
| Cost ranges, re-solve 0.01 inside/outside every finite end | SciPy (no) | plan unchanged inside, changed outside at 5 (wafer) + 4 (panel) ends | pass |
| Order-ceiling ranges, re-solve both ends +-0.01 lot | SciPy (no) | slope inside = order value at all 6 ends (SNB wafer; CUP, SNB panel); outside differs | pass |
| Hand derivation, reduced case | exact fractions, below (no) | prices 73.01, 24.37; ranges 21.19..27.18, 21.87..47.20; prices past the PLB lower end 92.70, 28.94 | pass |

Each comparison in the table except the hand derivation is a `PASS` or `FAIL` line in the `== 검증 ==` section (see below); the earlier asserts are gone, and a FAIL exits 1.

## Hand derivation (reduced case, minutes per day)
Reduced case: the wafer LP at its optimum with SNB fixed at its order ceiling 8 and only three rows kept: bump plating
PLB, the stepper EXP and the PI cure oven CUR. The other ten rows have slack along both ranges (checked by the sign of
each row's change below).

Kit values in minutes per lot: PLB: CUP 66 + 4 (anode, 25/1500 x 240) + 1.2 (bath, 25/15000 x 720) = 71.2; SNB and
RDL2 54 + 5.2 = 59.2. EXP: CUP and SNB 50 + 7.5 (setup) = 57.5; RDL2 3 x 40 + 3 x 50 + 6 x 7.5 = 315. CUR: RDL2
3 x 300 / 4 = 225. Minutes per day: PLB 1440 x 50/53 = 1358.4906; EXP 2 x 1440 x 100/103 - 2 x 24/336 x 240 =
2761.8308; CUR 1440 x 200/204 - 24/720 x 480 = 1395.7647.

1. With SNB = 8, PLB and EXP binding: 71.2 C + 59.2 R = 1358.4906 - 473.6 = 884.8906 and
   57.5 C + 315 R = 2761.8308 - 460 = 2301.8308. Determinant 71.2 x 315 - 59.2 x 57.5 = 19024.
   C = (315 x 884.8906 - 59.2 x 2301.8308) / 19024 = 7.4891; R = (71.2 x 2301.8308 - 57.5 x 884.8906) / 19024 = 5.9403.
2. Prices (per minute): 71.2 yP + 57.5 yE = 110 and 59.2 yP + 315 yE = 200 give yP = 23150/19024 = 1.21688
   and yE = 7728/19024 = 0.40622, i.e. 73.01 and 24.37 per hour. SNB's order value 100 - 59.2 yP - 57.5 yE = 4.60.
3. PLB gains t minutes: dC/dt = 315/19024, dR/dt = -57.5/19024. Upper end: C reaches 12 at
   t = (12 - 7.4891) x 19024/315 = 272.4 min = 4.54 h, so 27.18 h. Lower end: R rises, and CUR fills at
   R = 1395.7647/225 = 6.2034, t = -(6.2034 - 5.9403) x 19024/57.5 = -87.0 min = -1.45 h, so 21.19 h
   (C would reach 0 only at -452 min, R its ceiling 7 at -351 min). Of the other rows only DEV, PIC and PLR rise as
   t falls, and they have 871, 408 and 736 min of slack, far more than 87 min uses.
4. EXP gains t minutes: dC/dt = -59.2/19024, dR/dt = 71.2/19024. Upper end: CUR fills at
   t = 0.2631 x 19024/71.2 = 70.3 min = 1.17 h, so 47.20 h. Lower end: C reaches 12 at
   t = -4.5109 x 19024/59.2 = -1449.6 min = -24.16 h, so 21.87 h. As t grows, SPT is the only other row that rises
   (by 36 of its 327 spare minutes at the end); as t falls, RDL2 drops faster than CUP rises, and every non-binding
   row has at least as many RDL2 minutes as CUP minutes, so all of them fall.
5. Past the PLB lower end (and past the EXP upper end) CUR and PLB bind and C stays in between: 71.2 yP = 110 gives
   92.70 per hour for PLB, 59.2 yP + 225 yC = 200 gives 28.94 per hour for CUR; EXP's price is 0. Past the EXP upper
   end R stays 6.2034 and C = (884.8906 - 59.2 x 6.2034)/71.2 = 7.2704, profit 2840.42, flat. All match the re-solves.

## Panel variant: what comes from a source and what is assumed
Sources opened 2026-12-11 (imapsource.org PDFs, terms not stated, link only):
- Lujan, "Panel-level Fan-out: Relationship Between Panel Size and Cost Reduction", IMAPS 2024 Symposium,
  pp. 00254-00259, https://imapsource.org/article/129618 : Table I "Die per Wafer/Panel - 6x6mm Package": 300mm 1473,
  515x510mm 5929, 600x600mm 8100 (used: 5929/1473 = 4.025). Section II: "All dielectric and photoresist exposures take
  longer per panel than they do per wafer"; "Etching and plating equipment is assumed to be more expensive for
  handling panels (but throughput is unchanged)".
- Palesko and Lujan, "Cost Comparison of Fan-out Wafer-Level Packaging to Fan-out Panel-Based Packaging", IMAPS 2016,
  pp. 000180-000184, https://imapsource.org/article/57464 : III.E "if the imaging is done with a stepper, the
  throughput per package will be approximately the same with a panel versus a wafer since more exposures will be
  required on a panel" and "The time required to perform the pure batch processes such as sputtering and plating
  should be the same".
Assumed by this example: inspection takes the same time per package; coat, develop, descum, strip, cure and reflow
take the same time per panel; setup per lot visit unchanged; PM counted in wafers or kWh unchanged per package; tools,
availability and PM in hours unchanged; profit and orders per wafer-equivalent lot as on the wafer line; the 6x6 mm
package ratio applies to all three products. Neither paper gives an exposure time, a tool count or a throughput.
Sensitivity (assumed): with exposure 10 % shorter per package the panel line meets all orders and nothing binds.

## Known behaviour
- At exactly a range end the plan is degenerate (a basic value is 0 or at its ceiling, or a slack is 0); there the
  solver returned the prices of the new basis (EXP at 47.2 h: PLB 92.7, CUR 28.94). Compare slopes on either side.
- `Highs.getRanging()` returns cost-range arrays of n + m = 16 entries for 3 columns and 13 rows; the script reads
  the first 3, and those cost ranges agree with the re-solves. Bound arrays have 3 entries, row arrays 13.
- The model is exported from discopt as `.mps` with MAX, so HiGHS reports shadow prices, cost ranges and row-bound
  objectives in profit terms and the script no longer negates or swaps them. The earlier direct build (HiGHS minimising
  -profit, ranges negated and swapped back) is kept only as an independent check. HiGHS also reports ranges for
  non-binding rows; the script does not print them.

Not checked: two groups changing at once; non-full cure and strip batches; integer lots; other profits, orders or
seeds (none are random); other panel sizes (600x600 mm) or package ratios; the panel line's cost, capital or yield.

## Current checks (discopt model; 검증 section of `model.py` and the notebook)
The LP is written in discopt (rows `hours_<group>`, order ceiling as the upper bound) and exported as `.mps`; HiGHS reads
the file for plan, prices and `getRanging()`. Re-solves in part C use the same path. Limits: 60 s on discopt, HiGHS
and SciPy calls (HiGHS and discopt have no memory option); a non-optimal status prints `ERROR ...` and exits 1. The run
ends with 54 lines `PASS <check> (<rule>)`; `FAIL` and exit 1 otherwise (checked once with all tolerances set to -1).
- The rows of the table above, with their old tolerances: kit utilisation 1e-12; dual LP, basis algebra, re-solve slopes,
  plan changes at cost-range ends and order-ceiling slopes 1e-6 (for slopes, the outside slope must also differ by more
  than 1e-3).
- New, relative tolerance 1e-9, for the wafer and the panel line: discopt's own `solve()` against HiGHS on the exported file
  (profit, all three products, all 13 shadow prices); the earlier direct HiGHS build against the same (profit, plan, prices,
  all 13 right-hand-side ranges, profit at the ends of the binding groups, cost ranges and order-ceiling ranges of every
  product).
- Plan feasibility (13 rows, 0 <= x <= orders) at 1e-7; SciPy `linprog` on the wafer line (profit, plan, prices) at 1e-6;
  the exact-fraction hand derivation (CUP and RDL2 lots, both prices per hour) at 1e-6.
