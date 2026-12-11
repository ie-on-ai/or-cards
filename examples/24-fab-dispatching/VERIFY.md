# Verify card 24: dispatching rules in the SMT2020 wafer fab (follows card 18)

Versions: Python 3.12.12, numpy 2.5.4, scipy 1.18.1 (pinned in `requirements.txt`, nothing else installed), uv 0.13.4,
PySCFabSim-release commit `0dbff6a55c30978aa7d61d4cbd42cbf550c48e9a` (2026-08-05, "Add MIT License for PySCFabSim"),
Apple M5 Max, 18 cores. PySCFabSim has no PyPI release and no package metadata (no `setup.py` or `pyproject.toml`), so
`requirements.txt` cannot pin it; `model.py` downloads the commit's archive from GitHub and refuses to run unless a
SHA-256 over the 26 `simulation/*.py` files and `LICENSE` equals the value in the script.

Data: SMT2020 dataset 1 (HVLM), from the original download
`https://p2schedgen.fernuni-hagen.de/fileadmin/ess/uploads_p2schedgen/SMT2020/SMT2020.zip` (110,359,829 bytes,
Last-Modified 2023-03-02, SHA-256 `19c07bfb68cbc5838429531f27d51428155bb11baf58dc79f8caf84b09856872`, checked by
`model.py`). Terms: not stated. The download page lists the file without licence text (independent check),
and the four documents inside the zip (data specification PDF and DOCX, AutoSched AP documentation
PDF and DOCX) contain no licence, copyright or terms text (searched for "licen", "copyright", "terms", "permission").
`model.py` keeps 12 data files and 2 reports in `.cache/SMT2020_HVLM/` (not committed: the folder's `.gitignore` lists it) and deletes the zip.

## Feasibility (assessed before building)

| Question | Answer |
|---|---|
| (a) data at run time? | Yes. SMT2020.zip downloads from FernUni Hagen (HTTP 200; about 85 s here). The PySCFabSim archive (21 MB) downloads from GitHub at the pinned commit. Both once, into `.cache/`. |
| (b) under 3 min (10 at most)? | Only reduced. Single process, CPython 3.12: 60 simulated days of the full fab took 33.1 s, about 0.55 s per day. The simulator authors' own script runs 730 days for 10 seeds under PyPy (`greedy_runner.py`), about 400 s per run here: out of reach. Chosen: the full fab (1043 tools), 160 days, 3 rules x 5 seeds = 15 runs in parallel processes. Measured: see "Wall times". |
| (c) explainable to a production manager? | Yes. Lots, tools, release rate, cycle time, WIP, throughput and due dates are the manager's own terms; the rules are one line each. |

MiniFab was not built. The confirmed source for it (Stoeckermann et al., arXiv 2505.11135) gives only its layout:
"It incorporates routes with 6 steps on 5 machines." (section 2.2, PDF p. 5), two diffusion tools batching three lots,
three products, breakdowns and maintenance. It gives no processing times and says it changed them: "We furthermore
modify the processing times for each tool in the MiniFab model to vary between products." (section 3.1, PDF p. 11).
The MiniFab parameter sources it cites (Spier and Kempf 1995; El-Khouly et al. 2009) were not opened by the check, so
a SimPy MiniFab would rest on assumed numbers. The reduced SMT2020 run uses the public data as published and has a
published reference run to compare with (check 3).

## Design (fixed before the 15-run result)

Exploration before the design, all with seed 0: FIFO, CR, SPT and SRPT for 200 days. It showed that the initial WIP
from `WIP.txt` is gone before day 80 and that WIP keeps rising under FIFO and SPT. Then fixed: rules FIFO, CR, SPT
(SRPT dropped to keep three); seeds 0-4; horizon 160 days; window days 80-160; metrics below; verdict rule "differs"
only when the 95 % t-interval of the paired difference (same seed, n = 5, 4 degrees of freedom) excludes 0. The
seed count was not changed after the results were seen; check 4 runs a fresh replicate instead.

Rules: PySCFabSim sorts the lots waiting at a tool by a key tuple. All three rules keep its first four keys (lot breaks a
minimum-run batch of the tool's setup: last; lot under a queue-time limit: first; setup time it causes; priority, hot
lots first) and change only the last: FIFO = time the lot became free at this step (built in, `fifo`), CR = (due date -
now) / remaining mean processing time (built in, `cr`), SPT = mean processing time of the lot's current step, then FIFO
(added in `model.py`, the simulator unchanged).

Metrics, from each lot's release and completion time: throughput = lots completed in days 80-160 / 80; cycle time per
part = mean (completion - release) of lots of that part (regular and hot) released at day 0 or later and completed in
the window; WIP = time average of lots in the fab over the window; WIP rise = lots in the fab at day 160 minus at day 80;
on time = share of window completions at or before their due date.

## Result (`output.txt`; mean +- 95 % half-width over 5 seeds)

| | FIFO | CR | SPT | SMT2020 reference |
|---|---|---|---|---|
| throughput, lots/day | 51.55 +- 1.34 | 56.30 +- 0.65 | 48.77 +- 1.78 | 57.21 |
| cycle time part_3, days | 52.85 +- 1.39 | 53.34 +- 0.49 | 62.09 +- 3.04 | 50.94 |
| cycle time part_4, days | 32.40 +- 0.88 | 29.90 +- 0.22 | 34.58 +- 1.18 | 28.23 |
| WIP, lots (time average) | 2440.67 +- 63.71 | 2380.72 +- 20.33 | 2757.36 +- 95.83 | 2264.75 |
| WIP rise day 80 to 160, lots | 452.20 +- 107.36 | 72.20 +- 52.04 | 674.00 +- 142.67 | - |
| on time, % | 38.21 +- 9.95 | 61.19 +- 26.31 | 9.72 +- 1.10 | 89.68 |

Paired differences (same seed):

| | CR - FIFO | verdict | SPT - FIFO | verdict |
|---|---|---|---|---|
| throughput | +4.75 +- 0.85 | differs | -2.77 +- 1.93 | differs |
| cycle time part_3 | +0.49 +- 1.55 | no distinguishable difference | +9.24 +- 2.89 | differs |
| cycle time part_4 | -2.50 +- 0.95 | differs | +2.17 +- 1.46 | differs |
| WIP | -59.95 +- 71.31 | no distinguishable difference | +316.69 +- 89.46 | differs |
| WIP rise | -380.00 +- 67.87 | differs | +221.80 +- 154.02 | differs |
| on time | +22.98 +- 27.08 | no distinguishable difference | -28.49 +- 10.24 | differs |

Release rate of the order file: two regular lots every 51.69 min, two hot lots every 2016 min, one super hot lot every
27397.61 min, so 55.72 + 1.43 + 0.05 = 57.20 lots per day. Under CR the fab ships 56.30, under FIFO 51.55, under SPT
48.77. Even CR's WIP still rises (72.20 +- 52.04 excludes 0), but by about 0.9 lots a day against 5.7 (FIFO) and 8.4 (SPT).

## Check 1: Little's law on the outputs (printed by `model.py`)

| | TH x CT (all lots) | WIP measured | gap |
|---|---|---|---|
| FIFO | 51.55 x 42.44 = 2187.8 | 2440.7 | -10.4 % |
| CR | 56.30 x 41.58 = 2340.7 | 2380.7 | -1.7 % |
| SPT | 48.77 x 47.74 = 2328.7 | 2757.4 | -15.5 % |
| SMT2020 reference | 57.21 x 39.58 = 2264.3 | 2264.8 (reported) | 0.0 % |

Little's law holds for a fab in steady state. It holds for the reference run (three years after a one-year warm-up)
and nearly for CR, whose WIP barely moves. It fails for FIFO and SPT by 10.4 % and 15.5 %: their WIP rose by 452 and
674 lots inside the window, the lots that piled up are counted in the WIP but have not yet come out with their (longer)
cycle times. The failure is the expected sign of a fab that has not settled, not an accounting error; flow balance
confirms the accounting: releases minus completions per day equal the WIP rise per day, 57.198 - 51.55 = 5.648
against 452.20 / 80 = 5.653 (FIFO), 0.898 against 0.903 (CR), 8.428 against 8.425 (SPT), equal within the rounding
of the printed means.

## Check 2: one lot alone, against a hand sum (`check.py`, `check_output.txt`)

PySCFabSim runs one part_4 lot (and, separately, one part_3 lot) through its whole route with breakdowns, maintenance,
rework, sampling and the initial WIP removed by the simulator's own preprocessors, every time distribution set to zero
width, no setups and batches of one. The hand sum reads the same files with Python's `csv` module (not the simulator's
reader): per step, processing (per lot or per batch: PTIME; per wafer: 25 x PTIME; cascading: PTIME + 24 x
PartInterval) plus load and unload of the tool family, plus a move of 7.5 min between two steps whose places are listed
in `fromto.txt`.

| | steps | simulator | hand sum | difference |
|---|---|---|---|---|
| part_4 | 343 | 400.3409 h | 400.3409 h | 0.000000 s |
| part_3 | 583 | 679.4486 h | 679.4486 h | 0.000000 s |

The first three steps of route_4 by hand: 001_Diffusion per batch 501.33 min; 002_Wet_Etch per wafer, cascading, 0.852 +
24 x 0.639 = 16.188 min; 003_Def_Met per lot 17.994 min; 2 min load and unload at each step and two moves of 7.5 min:
501.33 + 16.188 + 17.994 + 3 x 2 + 2 x 7.5 = 556.512 min.
The first hand sum charged a move between every pair of steps and came out 150.0 min (part_4) and 352.5 min (part_3)
longer. The data explain it: `fromto.txt` lists only Fab to Fab, and the 10 (part_4) waiting steps on the `Delay_32`
family sit at place "Delay", so moves into and out of them carry no time. After reading the file this way the hand sum
agrees exactly; the moves total 2415.0 min (part_4) and 4012.5 min (part_3).

## Check 3: the SMT2020 reference run (published in the zip, read by `model.py` from `perf.rep` and `part.rep`)

The zip holds the SMT2020 authors' AutoSched AP model and its report files. The first independent check
confirmed only that the zip downloads (HTTP 200, 110,359,829 bytes). A second reader (2026-11-30) downloaded it again
(same size, Last-Modified and SHA-256) and checked the documents and reports against this note: every quotation
and every report figure below matches; only the initial-WIP lot count was corrected (2256 lots in the original
`WIP.txt`). The hand sums 575.7 h and 337.6 h were not re-derived. Their dispatching, from the AutoSched AP
documentation in the same zip: "The First-Come First-Served (FCFS) dispatching rule is applied in dataset 1
representing a fab owned by a semiconductor company that produces to stock." (section 3.10, PDF p. 13), with "hot lots
before regular lots (rank_HP)" and then "the least setup time (rank_RSETUP) and finally the FIFO (rank_FIFO)
criteria" (section 3.11, PDF p. 13). Reporting: "Here, the first year represents the warm-up phase" (section 4,
PDF p. 15). The `perf.rep` row `Period_3` (statistics from 01/01/2019 to the report time 12/31/2021) reads: LOTCOMPS
62647, CYCLEAVG 949:52:46, ONTIME% 89.68, WIPLOTAVG 2264.75. `part.rep`, `Period_3`: part_3 CYCLEAVG 1222:28:42,
XTHEORAVG 2.12; part_4 CYCLEAVG 677:37:11, XTHEORAVG 2.01. LOTSTARTS is 62631, so the reference fab shipped what it started. Throughput = 62647 / 1095 days = 57.21 lots per
day. `stngrp.rep`, `Period_3`, Litho: IDLE% 3.98 (UTIL% 82.45, DOWN% 6.55, PM% 7.02, SETUP% 4.16), so the litho group
is close to full in the reference too; in PySCFabSim (seed 0, days 80-160, a diagnostic run not kept in this folder)
Litho was busy, set up, in PM or down 87.8 % of the time under FIFO and 91.9 % under CR, with 820 and 584 lots
waiting for it at day 160. That litho explains the throughput gap is a reading of these numbers, not a tested claim.

The reference is consistent with itself and with the hand sum: Little's law 57.212 x 39.578 = 2264.3 against 2264.75
reported. Cycle time / x-factor gives 576.6 h (part_3) and 337.1 h (part_4); the hand sum of processing time weighted
by each step's sampling share gives 575.7 h and 337.6 h, inside the rounding of the two-decimal x-factor.

PySCFabSim against the reference (same data, a different simulator):

| | FIFO | CR | SPT |
|---|---|---|---|
| throughput | -9.9 % | -1.6 % | -14.8 % |
| cycle time part_3 | +3.7 % | +4.7 % | +21.9 % |
| cycle time part_4 | +14.8 % | +5.9 % | +22.5 % |
| WIP | +7.8 % | +5.1 % | +21.8 % |

The reference's own rule is FCFS, the counterpart of FIFO here, and on that rule PySCFabSim does not reproduce it:
throughput 9.9 % lower and WIP rising, where the reference ships the full release rate with steady WIP. CR comes
closest. The comparison is not like for like: one 3-year run after a 1-year warm-up against 5 runs of 80 days after
80 days, and the reference has no interval. Differences between the two simulators found in the PySCFabSim source
(their effect was not measured one by one):
- a batch starts only when full: `greedy.py` sets the batch to None when it has fewer lots than the maximum, where the
  data give a minimum and a maximum batch size (AutoSched documentation section 3.5);
- the key order puts the setup time before the priority (`dispatching/dispatcher.py`); AutoSched ranks priority first;
- a breakdown or maintenance only delays events already scheduled on that tool (`instance.py`, `handle_breakdown`), and a
  tool's events are cleared when it becomes free, so a tool that is idle when it breaks down stays available;
- no tool reservation for super hot lots (AutoSched documentation section 3.12) was found in the source;
- the loader skips initial lots on the last two steps of their route (11 of the 2255 lots left after `Init_Lot_3_1` is dropped, as in the simulator's copy; the original `WIP.txt` holds 2256: part_3 1433, part_4 823).

A second published comparison, different simulator and not the same set-up: Stoeckermann et al. (arXiv 2505.11135v1,
Table 5, PDF p. 15) report for "the SMT2020 model" (variant not named) on the commercial D-SIMCON simulator, normalised
to the highest value, completed wafers FIFO 100.0, CR 98.3, SPT 79.1. Normalised the same way, this run gives CR 100,
FIFO 91.6, SPT 86.6. SPT is last in both; FIFO and CR swap places.

## Check 4: data conversion and a fresh replicate (`check.py`)

- The SMT2020 files are UTF-16 for AutoSched; `model.py` converts them to the one-record-per-row text the simulator
  reads (ranking rules of a tool family joined on one row, `SuperHotLot` renamed `SuperHotLot_3`, blank rows dropped,
  initial lot `Init_Lot_3_1` dropped). Against the copy PySCFabSim ships at the pinned commit: 12 files, 10 identical
  bytes, all 12 identical records when read by the simulator's own reader (the other two differ in "10" versus "10.0"
  and in two trailing empty cells).
- Fresh replicate, seeds 5-9, same design: CR - FIFO throughput +4.49 +- 2.07, cycle time part_3 -0.38 +- 1.07 (no
  distinguishable difference), part_4 -2.33 +- 0.72, WIP -74.80 +- 48.00, WIP rise -359.40 +- 165.53, on time
  +28.86 +- 13.16; SPT - FIFO throughput -2.11 +- 1.61, part_3 +7.23 +- 4.09, part_4 +1.80 +- 0.90, WIP +259.69 +-
  123.08, WIP rise +169.00 +- 128.41, on time -21.50 +- 12.62. Rule means: throughput FIFO 51.97 +- 1.40, CR 56.46 +-
  0.82, SPT 49.85 +- 0.58; WIP FIFO 2454.89 +- 55.12, CR 2380.09 +- 9.68, SPT 2714.58 +- 94.28; WIP rise FIFO 418.60 +-
  111.98, CR 59.20 +- 65.59, SPT 587.60 +- 46.56; on time FIFO 31.00 +- 10.23, CR 59.87 +- 9.86, SPT 9.51 +- 5.53.
  10 of the 12 verdicts match the main run. The two that do not: CR - FIFO on WIP and on time are "no distinguishable
  difference" in the main run and "differs" in the replicate (same direction, CR lower WIP and more on time). The card
  claims neither.
- Initial-WIP lots finishing inside the window: 0 in all 30 runs.

## Determinism and wall times

`bash run.sh` twice: the cold run (both downloads) and the warm run printed identical output (`diff`, no difference).
`check.py` twice: identical apart from the corrected hand sum in check 2.
`unset VIRTUAL_ENV; python3 check_examples.py --only 24` from the repository root, twice: PASS (168 s), PASS
(181 s).

Wall times (real), this Mac, other jobs running at the same time (load average up to 28):
`bash run.sh` cold 218.09 s (about 85 s of it the 110 MB download), warm 171.04 s; `check_examples.py` 167.68 s and
180.84 s; `check.py` 194.26 s and 124.46 s. The warm runs sit at or just over the 3-minute aim, all under 10 minutes.
CPU time per `run.sh` about 1800 s: the 15 runs need about 15 free cores to finish in 2 to 3 minutes; on a 4-core
machine expect about 1800 / 4 s, 7 to 8 minutes (an estimate, not measured).
