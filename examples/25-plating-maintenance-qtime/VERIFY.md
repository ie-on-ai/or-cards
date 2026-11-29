# Verify card 25: plating-tool PM timing in the descum -> plating q-time zone (MDP, value iteration)

numpy 2.5.4, scipy 1.18.1, HiGHS 1.16.0 (highspy 1.16.0), Python 3.12.12; pinned in `requirements.txt` (the same three
pins as the earlier draft of this card; no other package is installed in the throwaway environment). Wall time of
`bash run.sh`: 35 to 44 s on an 18-core Apple M5 Max (direct runs 35 to 37 s, runs inside
`check_examples.py --only 25 --notebooks` 39 to 44 s, all PASS); CPU time about 437 s, almost all of it the
1,728 solves of the paper's grid in section F, which run in a process pool (about 8 minutes on one core).

Setting: the shared synthetic kit `kits/bumping-line/line.json` (every number assumed), validated by
`check_kit.validate` before the model is built; the kit's own check `python3 kits/bumping-line/check_kit.py`
prints PASS. Method source (not the setting), re-opened 2026-11-15 (TU/e repository PDF, cover sheet plus 10 pages,
licence "TAVERNE"): Geurtsen, Adan, Atan, WSC 2022, pp. 3110-3121, DOI 10.1109/WSC57314.2022.10015402,
https://pure.tue.nl/ws/files/268931701/pdf.pdf. No data is downloaded. No company data.

## Model as built

From the kit (section A of the output):
- step = the visit-weighted mean bump-plating time per lot, 0.5 x 66 + 0.5 x 54 = 60 min (CUP 0.5 at 66 min; SNB 0.3 and
  RDL2 0.2 at 54 min);
- anode and filter change every 1500 wafers = 60 lots, allowed 300 wafers = 12 lots early, 240 min = 4 steps;
- q-time Q2, descum -> bump plating, 480 min = 8 steps; zone cap 6 lots (US 6,647,307 Eq. (1) gives 8; the kit keeps a
  2-lot margin);
- descum MTBF 40 h, MTTR 2 h; plating MTBF 50 h, MTTR 3 h.

From the paper (kept as the method): two machines and one buffer with equal speeds (one lot per step each), states
(lots to the limit, zone, descum up/down, plating up/down) plus PM states, actions continue or PM, PM allowed when at
most F lots are left and forced at 0, the next limit stays as planned (sec. 2, Figure 4), long-run average reward, Tijms'
value iteration with the 0.01 % tolerance (Algorithm 1). The paper's rule for the end probabilities: "As exponential up
and down times are assumed, the probability of ending an up or down state for a time step of 200 seconds can be
determined for each machine type using the historical data." (p. 3117), so p = 1 - exp(-step / mean).

Read or assumed here:
- Reading A (main), as in the earlier draft: a PM chosen in a step stops plating from that step on for D steps and
  absorbs a plating stop under way; plating restarts as from "up". Reading B (sensitivity, section D): the step runs,
  then the PM.
- Blocked descum output is lost (the paper's equal-speed assumption). In the kit, descum takes 30 min per lot and has
  spare capacity (57.0 % utilised against 86.4 % for bump plating); the model does not use that speed.
- **The q-time term.** At a PM start with x lots in the zone, every one of them waits at least x + D steps: at most one
  lot enters per step, so the j-th youngest entered at least j steps ago, and the k-th in line starts plating at least
  D + k - 1 steps later. If x + D > Q (here x >= 5), all x need re-descum. The reward of the PM action subtracts W per
  such lot ("late lots"). This needs no new state. It is a lower bound: ages can be larger, plating can stop after the
  PM, and lots entering during the PM are not counted. W = 1 (main): a re-descum takes one descum step, which in this
  equal-speed model is at most one lot of output; W = 0 is the paper's objective; W = 5 prices the patent's warning
  that re-descum changes the plated shape (assumed weight).
- Exact age tracking does not fit cleanly: the zone's lot ages need the entry pattern of the last Q steps (up to 2^8
  patterns per zone level), which multiplies the state space; the Monte Carlo tracks ages instead.

## 1. Hand checks: PASS

| quantity | by hand | printed |
|---|---|---|
| descum, end of up / down per step | 1 - e^(-1/40) = 0.02469, 1 - e^(-1/2) = 0.39347 | 0.0247, 0.3935 |
| plating, end of up / down per step | 1 - e^(-1/50) = 0.01980, 1 - e^(-1/3) = 0.28347 | 0.0198, 0.2835 |
| model means 1/p (h) | 40.50 / 2.54, 50.50 / 3.53 | 40.5 / 2.54, 50.5 / 3.53 |
| states | (60 + 12 + 1) x 7 x 4 + (4 - 1) x 13 x 7 x 2 = 2044 + 546 | 2590 |
| late PM start | x + 4 > 8, so x >= 5 | zone >= 5 lots |
| PLB utilisation in the kit | (18 x 60 + 18 x 25 / 1500 x 240 + 18 x 25 / 15000 x 720) / (1440 x 50 / 53) = 1173.6 / 1358.5 | 86.4 % |
| VI (W = 1) against PM at the limit | 21.150 / 20.912 - 1 = 1.138 % (rounded inputs) | +1.141 % |

The discretisation lengthens the model's mean repair by about half a step (2.54 h against 2 h, 3.53 h against 3 h),
since a down state can end only at the end of a step.

## 2. Policy iteration against value iteration: PASS

Howard policy iteration (sparse LU solves, start from PM at the limit) on the same matrices:
- kit instance, W = 1: 0.847069 inside the VI bounds [0.847027, 0.847111], 4 iterations, 0 visited states with a
  different action; W = 0: 0.881300 in [0.881256, 0.881344], 3 iterations, 0; W = 5: 0.711637 in [0.711601, 0.711672],
  4 iterations, 0;
- the paper's grid (section F): inside the bounds in 864 of 864 instances in reading A (gap 3.9e-15) and in reading B
  (gap 6.6e-15; 127 instances with ties), as in the earlier draft.

## 3. LP of the MDP with HiGHS: PASS

State-action frequency LP (forced PM rows included, penalty in the PM reward), HiGHS 1.16.0: W = 1 0.847069, W = 0
0.881300, W = 5 0.711637, equal to VI and PI; in all three, the 336 window states the LP uses get the same action as VI.

## 4. Monte Carlo with its own step code and lot ages: PASS

`simulate` does not use the matrices. It keeps each run's zone as a first-in-first-out list of entry steps, 400 runs of
20,000 steps after 2,000 warm-up, seed 15, the same random numbers for every policy. A lot is re-descummed when it starts
plating more than 8 steps after it left descum. Per day (24 steps), mean +- 95 %:

| policy | lots/day MC / exact | late lots MC / exact | all re-descum | late PM start | other PM start | entered during a PM | met a plating stop |
|---|---|---|---|---|---|---|---|
| at the limit | 20.915 +- 0.009 / 20.912 | 0.953 +- 0.006 / 0.952 | 1.876 +- 0.011 | 0.953 | 0.041 | 0.068 | 0.814 |
| window, zone <= 4 | 20.939 +- 0.009 / 20.935 | 0.807 +- 0.006 / 0.806 | 1.898 +- 0.011 | 0.807 | 0.176 | 0.064 | 0.851 |
| VI, W = 1 | 21.153 +- 0.008 / 21.150 | 0.819 +- 0.006 / 0.820 | 1.627 +- 0.011 | 0.819 | 0.039 | 0.070 | 0.698 |

Every exact value lies inside its interval. The bound holds on every path: no lot that sat in the zone at a late PM
start was plated in time (0 in all three policies), and the re-descum rate of those lots equals the late-lot count. The
three right-hand columns are what the MDP's term does not see; they are about half of all re-descum.

## 5. The paper's numbers (section F, W = 0, the paper's parameters): reproduced in part, unchanged

The generalised code (machine matrices as arguments, the penalty term at zero) prints exactly the numbers of the
earlier draft: Figure 6 instance 9592 states, 18,762 VI iterations, bounds [0.680033, 0.680101], PM at the limit
0.669302, VI 0.680067, improvement 1.608 %; Table 2 over 864 instances (paper: 863):

| column | example mean [smallest, largest] | paper Mean / Minimum row / Maximum row |
|---|---|---|
| throughput % | 1.661 [0.045, 3.812] | 1.129 / 0.002 / 3.318 |
| buffer % | -5.222 [-32.886, 1.931] | 0.937 / 5.701 / -3.112 |
| buffer start % | -40.679 [-77.337, -8.976] | -31.875 / 2.620 / -82.143 |
| buffer during % | -18.527 [-64.589, -2.492] | -7.928 / 2.274 / -37.238 |
| window % | -55.910 [-82.839, -41.413] | -56.158 / -23.065 / -90.225 |

7 instances lie above the paper's maximum 3.318 %. Reading B gives a mean of 0.778 % [0.015, 2.117]. The paper's mean
1.129 % lies between the two readings. The paper's Table 2 rows are not sorted per column, so they are compared with
the example's range only. Not reproduced, as before: the paper's mean, its D-U policy feature, the rise in mean buffer,
the RL results and the real-line Table 3.

## Not checked

- Whether descum's spare capacity in the kit changes the answer: the model gives descum the plating speed; a faster
  feeder refills the zone sooner, which should shrink the throughput gain and keep the zone fuller at PM starts. Not run.
- A hold rule (stop feeding descum ahead of the PM, or during it) is not an action in this MDP.
- The kit's other PM on the same tool (bath dump every 15,000 wafers, 720 min) and descum's own chamber clean are not
  modelled; the per-lot plating time is the mix mean, not each product's time.
- The Figure 5 transition check of the earlier draft is not repeated; the hand checks above cover the new parameters.
- W = 5 is not simulated.
