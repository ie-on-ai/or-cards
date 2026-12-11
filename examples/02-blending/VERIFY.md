# VERIFY - card 2, blending (LP)
Versions: Python 3.12.12, discopt 0.12.0, SciPy 1.18.1, HiGHS 1.16.0, NumPy 2.5.4. Synthetic numbers. Timings are printed by the run but vary, so none is quoted here.

Model: min 2A+5B+4C; A+B+C=100; content 0.2A+0.6B+0.4C>=40; impurity 0.05A+0.01B+0.04C<=2.5; all >=0.

**Hand calculation** (impurity binds, C=0): A+B=100 and 0.05A+0.01B=2.5 -> 0.04A=1.5 -> A=37.5, B=62.5.
Cost 2*37.5+5*62.5 = 387.5. Content = 0.2*37.5+0.6*62.5 = 45 >= 40 (slack, so its shadow price is 0).
Why C=0: C would cost 4 and carry impurity 0.04; the hand pair A,B is cheaper (see vertex check).
Shadow price of impurity: moving 0.1 kg of impurity allowance shifts 2.5 kg from B to A, saving 2.5*(5-2)=7.5, so 75 per kg.

| Check | Result | Expected | Pass |
|---|---|---|---|
| HiGHS kg A,B,C / cost | 37.5, 62.5, 0 / 387.5 | hand: 37.5, 62.5, 0 / 387.5 | pass |
| Exact vertex enumeration (all tight-constraint triples, cheapest feasible) | 37.5, 62.5, 0 / 387.5 | same | pass |
| Shadow price impurity | 75 | hand 75 | pass |
| Re-solve impurity limit +0.1 kg: cost change | -7.5 | -7.5 | pass |
| Content spec shadow price / re-solve +1 kg spec | 0 / 0 | not binding -> 0 | pass |

Result: **PASS**. Caveat found: a +1 kg step on the impurity limit (to 3.5) changes the answer to 50/50 and cost 350 (change -37.5, not -75):
the content spec becomes binding and the basis changes. A shadow price holds only for a small range (here 2.5 to 3.0 kg: 75*0.5 = 37.5, which matches). I first used limit 3.0 and got a degenerate vertex (shadow price 0 for a
binding constraint); the example uses 2.5 to avoid that. Worth a sentence in the card: duals at a degenerate vertex are not unique.

## Current checks (discopt model; 검증 section of `model.py` and the notebook)
The model is written in discopt with the rows `total`, `content_spec`, `impurity_spec` and solved by discopt's own call.
Every solver call has a time limit of 60 s (HiGHS has no memory option; SciPy gets `time_limit`); a status other than
optimal prints `ERROR ...` and exits 1. The run ends with 13 lines `PASS <check> (tol 1e-9)` (`FAIL` and exit 1 otherwise;
checked once with the tolerance set to -1), comparing the cost, all three kg values and both shadow prices:
- feasibility of the plan against total, content, impurity and x >= 0;
- hand solve (kg of A, B, C and cost) and exact vertex enumeration (kg of A, B, C and cost);
- re-solves: impurity limit +0.1 kg (saving = 75 x 0.1) and content spec +1 kg (change 0);
- the exported `.mps` read and solved by HiGHS (highspy): cost, kg of A, B, C, both shadow prices (the HiGHS row dual of
  the `<=` row has the opposite sign and is read accordingly);
- SciPy `linprog` on the same data: cost, kg of A, B, C, both shadow prices.
