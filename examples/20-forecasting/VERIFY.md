# Verify card 20: forecasting under six generated conditions

statsforecast 2.1.1, utilsforecast 0.2.17, scipy 1.18.1, numpy 2.5.4, pandas 2.3.3, Python 3.12.12 (pinned in
`requirements.txt`, unchanged). Apple M5 Max, 18 CPU cores. Generated series only: no download, no licence, no
company data.

## Design (fixed in `model.py` before the first run)

Six families of monthly series, 50 independent series each (seeds 0..49). Each family changes one thing from the
baseline; `t` = month 0..131, `season(t) = sin(2 pi t/12) + 0.3 cos(4 pi t/12)`, `z` standard normal, series `i`
draws the same `z` (seed `i`) in every family.

| family | recipe | history |
|---|---|---|
| a baseline | 200 + 2 t + 40 season(t) + 5 z | 120 months |
| b high noise | as a, noise sd 25 | 120 |
| c growing season | (200 + 2 t)(1 + 0.2 season(t)) + 5 z | 120 |
| d level shift | as a, minus 80 from 6 months before the forecast origin onward | 120 |
| e short history | last 48 months of a (36 history + 12 held out) | 36 |
| f no season | 200 + 2 t + 5 z | 120 |

Fit on the history, forecast the next 12 months, one fixed origin. No rolling origin: the level shift and the
short history are defined relative to the origin, so a second origin 12 months earlier would put the shift inside
its test year and change the history length. SeasonalNaive, AutoETS, AutoARIMA (season length 12), all 300 series
in one `StatsForecast(..., n_jobs=-1).forecast` call. Per-series MASE = MAE over the 12 held-out months / mean
|y[t] - y[t-12]| over the history.

Rule: per family, paired d = MASE(X) - MASE(Y); median of d and 95 % percentile bootstrap interval of the median
(2000 resamples of the series, seed 2026). "X is better than Y under this condition" only if the interval excludes
0, else "no distinguishable difference under this condition". Same rule for SeasonalNaive vs each Auto model.

The series count (50) was set before the run. The run took about 11 s, so more series would have fitted the
3-minute budget; the count was not changed after the results were seen. Instead, check 6 runs a fresh replicate.

## Result (`output.txt`)

| family | median MASE SN / ETS / ARIMA | ETS - ARIMA median [95 % interval] | verdict | baseline beats a model |
|---|---|---|---|---|
| a | 0.963 / 0.184 / 0.184 | -0.005 [-0.009, 0.001] | no distinguishable difference | no |
| b | 0.965 / 0.633 / 0.680 | -0.032 [-0.042, -0.011] | AutoETS better | no |
| c | 0.963 / 0.194 / 0.256 | -0.068 [-0.085, -0.045] | AutoETS better | no |
| d | 1.559 / 0.410 / 0.576 | -0.127 [-0.229, -0.052] | AutoETS better | no |
| e | 0.968 / 0.205 / 0.222 | -0.016 [-0.035, -0.007] | AutoETS better | no |
| f | 0.963 / 0.180 / 0.175 | 0.000 [-0.005, 0.003] | no distinguishable difference | no |

AutoARIMA is better than AutoETS under none of the six. SeasonalNaive loses to both Auto models under all six
(every SeasonalNaive - model interval lies above 0; the smallest lower end is 0.219, family b vs AutoARIMA).

## Independent checks (`check.py`, output in `check_output.txt`)

1. **Generator.** The recipe typed again from the docstring, seed 7: max |model - hand| = 0.0 in all six families.
2. **Forecasts by a second path.** `StatsForecast.fit` then `predict` against the single `forecast` call: max
   difference 0.0 for all three models over 300 series. Forms chosen (top counts of 50):
   a ETS(A,A,A) 45; c ETS(M,A,M) 50 (the generating form), AutoARIMA (1,0,0)(1,1,0) 19;
   d ETS(M,A,A) 49, AutoARIMA (0,1,1)(0,1,1) 13 and (1,1,0)(0,1,1) 12; e AutoARIMA (0,0,0)(0,1,0) 20;
   f ETS(A,A,N) 46 (no season, correctly dropped), AutoARIMA (0,1,1)(0,0,0) 17.
3. **MASE.** `utilsforecast.losses.mase` (seasonality 12) on all 300 series: max |difference| 4.4e-16 for each
   model. By hand (numpy) for series d-00: history 120 months, scale 25.3129; SeasonalNaive MAE 36.1607, MASE
   1.428550; AutoETS MAE 7.8019, MASE 0.308218; AutoARIMA MAE 17.2736, MASE 0.682406. Hand, `model.py` and
   utilsforecast agree to six decimals; the SeasonalNaive forecast equals the last 12 history months.
4. **Noiseless pure season** (200 + 40 season(t), no trend, no noise). SeasonalNaive's held-out MAE is 1.089e-13,
   zero up to float rounding, as expected. But the MASE scale is 5.395e-14, also zero, so MASE is 0/0 and undefined;
   the printed ratio 2.020 is rounding noise over rounding noise. The expectation "seasonal-naive MASE near 0"
   therefore cannot be checked with this scaling; what is confirmed is the zero error. With noise sd 5 added
   (seeds 0..49) the seasonal-naive MASE median is 1.085, near 1 as expected when numerator and scale are both noise.
   Consistent with this, families a and f print identical SeasonalNaive figures (0.963, 0.877, 1.098, 0 %):
   an additive season cancels in y[t] - y[t-12] and both families use the same noise.
5. **Bootstrap.** `scipy.stats.bootstrap` (percentile, 2000 resamples) with the same seed 2026 reproduces every
   interval to three decimals (it appears to draw the same index matrix from the generator; an inference, not
   checked in scipy's source). With seed 1 (other draws) the interval ends move by at most 0.019 (family d,
   SeasonalNaive - AutoARIMA lower end 0.920 vs 0.901) and all 18 verdicts are the same.
6. **Fresh replicate, seeds 50..99** (same recipe, same rule). AutoETS - AutoARIMA: a -0.005 [-0.009, 0.001],
   b -0.028 [-0.062, -0.004], c -0.067 [-0.085, -0.057], d -0.187 [-0.261, -0.102], e -0.022 [-0.039, -0.006],
   f 0.000 [-0.003, 0.002]. All six verdicts match the main run, and SeasonalNaive again loses to both models in all
   six families (12 of 12 verdicts match).
7. **Determinism.** `bash run.sh` run three times (twice before writing `output.txt`, once to write it): `diff`
   finds no difference. `python3 check_examples.py --only 20` run twice: PASS both times.

Wall time (real): `bash run.sh` 11.06 s, 10.45 s; `check_examples.py --only 20` 10.85 s and 11.02 s (it reports
11 s each); `check.py` 36.45 s and 34.71 s. CPU time about 147 to 154 s per experiment run, spread over 18 cores.

## Reading

PASS for the computation: generator, forecasts, MASE and intervals each agree with an independent path, and the
run is deterministic. The verdicts hold for these six generated families at these settings (noise sd 25, shift 80
at 6 months, season factor 0.2, 36 months). Sizes were not varied, so nothing is claimed about smaller or larger
effects. Two verdicts sit close to 0: family a (upper end 0.001, no difference) and family e (upper end -0.007,
AutoETS better by a small margin); both repeated in the replicate. The earlier single-series result and the
earlier public airline-series result are not evidence for any of these conditions. Nothing here is about plant data.

Not checked: forecasts with a second library (the earlier version compared statsmodels on one series; the model
forms differ per series here and were not refitted in statsmodels), prediction intervals, mean or worst-case
errors (the rule uses the median), more than one forecast origin.
