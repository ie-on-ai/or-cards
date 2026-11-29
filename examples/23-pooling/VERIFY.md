# Verify card 23: pooling (Haverly, MINLPLib `haverly`) (pyscipopt 6.3.0 with SCIP 10.0, SciPy 1.18.1, numpy 2.5.4, Python 3.12.12). Wall time of `bash run.sh` about 3 s.
Data: the Haverly instance as published in MINLPLib (minlplib.org/haverly.html, site licence "CC-BY 4.0" per minlplib.org/doc.html, re-read 2026-11-14). The instance has no company data. Names such as "lots" and "tank" are stand-ins.

## 1. Published numbers: PASS
- MINLPLib page (opened by me on 2026-11-14): primal bound -400; dual bounds ANTIGONE -600, BARON -400.0000004, COUENNE -400, GUROBI -400, LINDO -400, SCIP -400.0000019; 12 variables, 3 nonlinear variables, type QCP.
- SCIP on my own transcription of the model (coded from the data in the page's equations e1 to e9): objective -400.0000, dual bound -400.0000, gap 0.
- SCIP on the file downloaded at run time from https://minlplib.org/lp/haverly.lp: objective -400.0000. The downloaded file is byte-identical to the copy saved by the source check (`advanced/code-cards-01-04/card2_haverly.lp`, compared with `cmp` on 2026-11-14).
- Not a match, and why: the published ANTIGONE dual bound is -600; my own McCormick LP relaxation gives -500. Both are valid lower bounds on a minimisation (each is at or below the optimum -400) and they differ because they are different relaxations. They are not expected to agree.

## 2. Hand calculation: PASS
- Global plan: buy B = 100 only, so the pool holds B alone and q = 1 %. Pool 100 goes to Y; C 100 goes to Y. Y = 200 units, contaminant (100 x 1 + 100 x 2) / 200 = 1.5, exactly at the limit. Cost 16 x 100 + 10 x 100 = 2600, revenue 15 x 200 = 3000, profit 400 (objective -400).
- Local plan: buy A = 50 into the pool (q = 3 %), C = 50 straight to X, pool 50 to X. X = 100, contaminant (3 x 50 + 2 x 50) / 100 = 2.5, at the limit. Cost 6 x 50 + 10 x 50 = 800, revenue 9 x 100 = 900, profit 100.
- Both match the solver output to the printed digits.

## 3. Brute force on the pool quality: PASS
For fixed q every row is linear, so each q is an LP (HiGHS through SciPy `linprog`; it shares no code with SCIP). 2001 values of q from 1 to 3 give best profit 400.0000 at q = 1.000, the same as SCIP. The profit-versus-q curve has two peaks with positive profit: q = 1.000 (profit 400) and q = 3.000 (profit 100). The second peak is the local optimum below. Grid step 0.001; a peak narrower than that could be missed, but the curve is piecewise smooth and the SCIP global result covers the whole range.

## 4. Second solver, local NLP: PASS
SciPy SLSQP, 200 random starts (seed 0): profit 400 from 160, profit 100 from 27, profit 0 from 11, other or not converged 2. A hand-picked start (A = 50, C->X = 50, pool->X = 50, q = 3) stays at profit 100 with all constraints met to 1e-9. The profit 0 outcome is the plan that buys nothing; with no flow, q has no effect, so every q is stationary. The three named values (400, 100, 0) all reproduce the picture from the grid check.
Limit: SLSQP stopping at 100 shows that a local solver stops there. It does not prove 100 is a strict local maximum in every direction; the grid check and SCIP restricted to q >= 2.5 (profit 100) support it.

## 5. Sequential LP: PASS (as a description of what a naive loop does)
Guess q, solve the LP, recompute q from the pool flows, repeat. From the 21 starts q0 = 1.0, 1.1, ..., 3.0 only q0 = 1.0 ends at profit 400; q0 = 3.0 ends at 100; q0 = 1.5 stops at 300; q0 = 2.5 stops at 50; nine starts (q0 = 1.6 to 2.4) stop at 0. The stops at 300 and 50 are not local optima of the NLP: SLSQP started there moves on to 400 and 100. So the loop stops at points that are only fixed points of the guess-and-update rule. The loop is my own simple version; Haverly's recursion method itself was not read.

## 6. Time and versions
Everything runs in about 3 s (SCIP solves in a few ms; the grid is 2001 LPs). Not tested: a second global solver (none installable by pip without system installs was tried), larger pooling instances, scaling.
