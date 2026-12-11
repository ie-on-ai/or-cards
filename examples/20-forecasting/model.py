"""Card 20: under which conditions is AutoETS or AutoARIMA the better monthly forecaster?  Generated series only.

Six families of monthly series, each from a known recipe; 50 independent series (seeds 0..49) per family.
Every family changes ONE thing from the baseline (t = month 0..131, season(t) = sin(2 pi t/12) + 0.3 cos(4 pi t/12)):
  a  baseline        y = 200 + 2 t + 40 season(t) + 5 z          10-year history (120 months)
  b  high noise      noise sd 25 instead of 5
  c  growing season  y = (200 + 2 t)(1 + 0.2 season(t)) + 5 z     season size grows with the level (multiplicative)
  d  level shift     baseline, level drops by 80 units 6 months before the forecast origin and stays down
  e  short history   only the last 3 years (36 months) of the baseline series are given to the models
  f  no season       y = 200 + 2 t + 5 z
z is standard normal noise; series i draws the same z (seed i) in every family.  No download, no company data.

Each model is fitted on the history and forecasts the next 12 months (one fixed holdout: the level shift and the
short history are defined relative to that forecast origin, so an earlier second origin would change the
condition).  Models (statsforecast, season length 12): SeasonalNaive ("same month last year"), AutoETS,
AutoARIMA.  All 300 series go through one StatsForecast call (n_jobs=-1).
Score per series: MASE = MAE over the 12 held-out months / mean |y[t] - y[t-12]| over the history.

Decision rule, fixed before the results were seen:
  per family, d = MASE(X) - MASE(Y) for each series (paired); report the median of d and a 95 % percentile
  bootstrap interval of that median (2000 resamples of the series, seed 2026).  "X is better than Y under this
  condition" is printed only when the interval excludes 0 (upper end below 0: X better; lower end above 0: Y
  better); otherwise "no distinguishable difference under this condition".  Used for AutoETS vs AutoARIMA, and
  for SeasonalNaive vs each Auto model to decide whether the baseline beats a model.  The conclusions cover these
  generated families only, not real plant data.

No solver is called (statsforecast fits models; the run has a fixed size), so there is no solver time limit.
After the report, a "검증" section prints one PASS/FAIL line per independent check (generator typed by hand, forecast by
a second path, MASE by utilsforecast and by hand, noiseless season, bootstrap against scipy, a fresh replicate); the rule
or tolerance is printed, not the residual, and any FAIL exits with status 1.
"""
import sys
import numpy as np, pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import SeasonalNaive, AutoETS, AutoARIMA

N_SERIES, HISTORY, HOLDOUT, SHORT, SEASON = 50, 120, 12, 36, 12
N_BOOT, BOOT_SEED = 2000, 2026
MODELS = ["SeasonalNaive", "AutoETS", "AutoARIMA"]
CONDITIONS = {
    "a": "baseline: 10-year history, trend, fixed yearly season, noise sd 5",
    "b": "high noise: noise sd 25",
    "c": "growing season: season size proportional to the level (multiplicative)",
    "d": "level shift: level drops by 80 units 6 months before the forecast origin",
    "e": "short history: last 3 years only",
    "f": "no season: trend + noise",
}
DATES = pd.date_range("2015-01-01", periods=HISTORY + HOLDOUT, freq="MS")


def season(t):
    return np.sin(2 * np.pi * t / 12) + 0.3 * np.cos(4 * np.pi * t / 12)


def series(cond, i):
    """History + 12 held-out months of series i in family cond (numpy array)."""
    t = np.arange(HISTORY + HOLDOUT)
    z = np.random.default_rng(i).standard_normal(HISTORY + HOLDOUT)
    level = 200 + 2.0 * t
    if cond == "c":
        y = level * (1 + 0.2 * season(t)) + 5 * z
    elif cond == "f":
        y = level + 5 * z
    else:
        y = level + 40 * season(t) + (25 if cond == "b" else 5) * z
    if cond == "d":
        y = y - 80 * (t >= HISTORY - 6)
    if cond == "e":
        y = y[-(SHORT + HOLDOUT):]
    return y


def build(seeds=range(N_SERIES)):
    """Long data frame of every series (unique_id like 'd-07'), split into history and the held-out year."""
    frames = []
    for cond in CONDITIONS:
        for i in seeds:
            y = series(cond, i)
            frames.append(pd.DataFrame({"unique_id": f"{cond}-{i:02d}", "ds": DATES[-len(y):], "y": y}))
    df = pd.concat(frames, ignore_index=True)
    last = df.groupby("unique_id").ds.transform("max")
    cut = last - pd.DateOffset(months=HOLDOUT)
    return df[df.ds <= cut].reset_index(drop=True), df[df.ds > cut].reset_index(drop=True)


def forecast(train):
    models = [SeasonalNaive(season_length=SEASON), AutoETS(season_length=SEASON), AutoARIMA(season_length=SEASON)]
    return StatsForecast(models=models, freq="MS", n_jobs=-1).forecast(df=train, h=HOLDOUT)


def mase_table(train, test, fc):
    """One row per series: condition and the MASE of each model."""
    fc = fc.merge(test, on=["unique_id", "ds"]).sort_values(["unique_id", "ds"])
    rows = []
    for uid, g in fc.groupby("unique_id", sort=True):
        h = train.loc[train.unique_id == uid, "y"].to_numpy()
        scale = np.mean(np.abs(h[SEASON:] - h[:-SEASON]))
        rows.append({"unique_id": uid, "cond": uid[0],
                     **{m: np.mean(np.abs(g.y.to_numpy() - g[m].to_numpy())) / scale for m in MODELS}})
    return pd.DataFrame(rows)


def paired(d):
    """Median of the paired differences and its 95 % percentile bootstrap interval."""
    idx = np.random.default_rng(BOOT_SEED).integers(0, len(d), size=(N_BOOT, len(d)))
    lo, hi = np.percentile(np.median(d[idx], axis=1), [2.5, 97.5])
    return np.median(d), lo, hi


def verdict(x, y, lo, hi):
    if hi < 0:
        return f"{x} is better than {y} under this condition"
    if lo > 0:
        return f"{y} is better than {x} under this condition"
    return "no distinguishable difference under this condition"


def report(tab):
    print("Rule (fixed before the run): 'X is better than Y' only if the 95 % bootstrap interval of the median")
    print("paired MASE difference X - Y excludes 0. Generated series only.\n")
    summary = []
    for cond, label in CONDITIONS.items():
        g = tab[tab.cond == cond]
        best = g[MODELS].to_numpy().argmin(axis=1)
        print(f"({cond}) {label} -- {len(g)} series")
        print("    model          median MASE    p10    p90   best on")
        for k, m in enumerate(MODELS):
            p10, med, p90 = np.percentile(g[m], [10, 50, 90])
            print(f"    {m:14s} {med:11.3f} {p10:6.3f} {p90:6.3f} {100 * np.mean(best == k):6.0f} %")
        lines = []
        for x, y in [("AutoETS", "AutoARIMA"), ("SeasonalNaive", "AutoETS"), ("SeasonalNaive", "AutoARIMA")]:
            med, lo, hi = paired(g[x].to_numpy() - g[y].to_numpy())
            v = verdict(x, y, lo, hi)
            lines.append(v)
            print(f"    {x + ' - ' + y:26s} median {med:7.3f}  95 % interval [{lo:7.3f}, {hi:7.3f}]  -> {v}")
        wins = [m for m, v in zip(["AutoETS", "AutoARIMA"], lines[1:]) if v.startswith("SeasonalNaive is better")]
        print(f"    baseline beats a model: {'yes, ' + ' and '.join(wins) if wins else 'no'}\n")
        summary.append((cond, lines[0]))
    print("Conclusions (generated conditions only):")
    for cond, v in summary:
        print(f"  ({cond}) AutoETS vs AutoARIMA: {v}")


def verify(train, test, fc, tab):
    """PASS/FAIL lines for the card's independent checks. The rule or tolerance is printed, not the residual."""
    from collections import Counter
    from scipy import stats
    from statsforecast.models import SeasonalNaive, AutoETS, AutoARIMA
    from utilsforecast.losses import mase as uf_mase
    verdicts, failed = [], []

    def check(name, ok):
        verdicts.append(f"{'PASS' if ok else 'FAIL'} {name}")
        if not ok:
            failed.append(name)

    TOL = 1e-12
    cols = ["unique_id", "ds"] + MODELS
    fc = fc[cols].sort_values(["unique_id", "ds"]).reset_index(drop=True)

    # 1. generator: the recipe typed again by hand, series 7, every family
    t = np.arange(HISTORY + HOLDOUT); z = np.random.default_rng(7).standard_normal(HISTORY + HOLDOUT)
    s = np.sin(2 * np.pi * t / 12) + 0.3 * np.cos(4 * np.pi * t / 12)
    hand = {"a": 200 + 2 * t + 40 * s + 5 * z, "b": 200 + 2 * t + 40 * s + 25 * z, "c": (200 + 2 * t) * (1 + 0.2 * s) + 5 * z,
            "d": 200 + 2 * t + 40 * s + 5 * z - 80 * (t >= 114), "e": (200 + 2 * t + 40 * s + 5 * z)[-48:], "f": 200 + 2 * t + 5 * z}
    check(f"generator, series 7: model = recipe typed by hand, every family (tol {TOL:g})",
          all(np.max(np.abs(series(c, 7) - hand[c])) <= TOL for c in hand))

    # 2. counts: 6 families x 50 series, history and held-out months, every forecast present
    sizes = train.groupby("unique_id").size().groupby(lambda u: u[0]).agg(["min", "max"])
    ok = all(sizes.loc[c, "min"] == sizes.loc[c, "max"] == (SHORT if c == "e" else HISTORY) for c in CONDITIONS)
    ok = ok and train.unique_id.nunique() == 6 * N_SERIES and bool((test.groupby("unique_id").size() == HOLDOUT).all())
    ok = ok and len(fc) == 6 * N_SERIES * HOLDOUT and not fc[MODELS].isna().any().any()
    check("counts: 300 series, 120 history months (36 in family e), 12 held-out months each, 3600 forecasts per model, no gaps (exact)", ok)

    # 3. forecasts: the one forecast() call against fit() followed by predict()
    models = [SeasonalNaive(season_length=SEASON), AutoETS(season_length=SEASON), AutoARIMA(season_length=SEASON)]
    sf = StatsForecast(models=models, freq="MS", n_jobs=-1).fit(train)
    fc2 = sf.predict(h=HOLDOUT).sort_values(["unique_id", "ds"]).reset_index(drop=True)
    check("forecast() = fit() + predict(), all 3 models, every series and month (tol 1e-9)",
          all(np.max(np.abs(fc2[m].to_numpy() - fc[m].to_numpy())) <= 1e-9 for m in MODELS))
    # model forms chosen (printed by the card; here only that every series got one)
    uids = list(sf.uids)
    forms = Counter(sf.fitted_[k, 1].model_["method"] for k in range(len(uids)) if uids[k].startswith("c-"))
    check("family c: AutoETS chose ETS(M,A,M) for all 50 series, the form that generated them (exact)", forms == Counter({"ETS(M,A,M)": N_SERIES}))

    # 4. MASE: utilsforecast for every series
    uf = uf_mase(fc.merge(test, on=["unique_id", "ds"]), models=MODELS, seasonality=SEASON, train_df=train).set_index("unique_id")
    tb = tab.set_index("unique_id")
    check(f"MASE = utilsforecast mase, 3 models x 300 series (tol {TOL:g})",
          all(np.max(np.abs(tb[m] - uf.loc[tb.index, m])) <= TOL for m in MODELS))

    # 5. MASE by hand (numpy) for series d-00, and SeasonalNaive = last 12 history months
    uid = "d-00"
    h = train.loc[train.unique_id == uid, "y"].to_numpy(); a = test.loc[test.unique_id == uid, "y"].to_numpy()
    f = fc[fc.unique_id == uid]
    scale = np.mean(np.abs(h[SEASON:] - h[:-SEASON]))
    check(f"hand MASE for series {uid}, 3 models (tol {TOL:g})",
          all(abs(np.mean(np.abs(a - f[m].to_numpy())) / scale - tb.loc[uid, m]) <= TOL for m in MODELS))
    check(f"SeasonalNaive forecast = last 12 history months, series {uid} (tol 1e-9)",
          bool(np.allclose(f.SeasonalNaive.to_numpy(), h[-SEASON:], rtol=0, atol=1e-9)))

    # 6. noiseless pure season: seasonal naive repeats the history, hold-out error is 0 up to rounding (MASE itself is 0/0)
    y0 = 200 + 40 * s
    d0 = pd.DataFrame({"unique_id": "pure", "ds": DATES, "y": y0})
    f0 = StatsForecast(models=[SeasonalNaive(season_length=SEASON)], freq="MS").forecast(df=d0.iloc[:HISTORY], h=HOLDOUT)
    check("pure season without noise: SeasonalNaive hold-out MAE = 0 (tol 1e-9)",
          np.mean(np.abs(d0.y.to_numpy()[HISTORY:] - f0.SeasonalNaive.to_numpy())) <= 1e-9)
    r = []
    for i in range(N_SERIES):
        y2 = 200 + 40 * s + 5 * np.random.default_rng(i).standard_normal(HISTORY + HOLDOUT)
        r.append(np.mean(np.abs(y2[HISTORY:] - y2[HISTORY - SEASON:HISTORY])) / np.mean(np.abs(y2[SEASON:HISTORY] - y2[:HISTORY - SEASON])))
    check("pure season + noise sd 5, series 0 to 49: SeasonalNaive MASE median within 0.1 of 1", abs(np.median(r) - 1) <= 0.1)

    # 7. bootstrap: reproducible, and against scipy.stats.bootstrap (same seed: close; other seed: same verdicts)
    g0 = tab[tab.cond == "d"]
    d0v = g0["AutoETS"].to_numpy() - g0["AutoARIMA"].to_numpy()
    check("bootstrap reproducible: same seed gives the same interval twice (exact)", paired(d0v) == paired(d0v))
    close_ok, same = True, 0
    for cond in CONDITIONS:
        g = tab[tab.cond == cond]
        for x, yv in [("AutoETS", "AutoARIMA"), ("SeasonalNaive", "AutoETS"), ("SeasonalNaive", "AutoARIMA")]:
            d = g[x].to_numpy() - g[yv].to_numpy()
            med, lo, hi = paired(d)
            ci, ci1 = (stats.bootstrap((d,), np.median, n_resamples=N_BOOT, method="percentile",
                                       random_state=np.random.default_rng(sd)).confidence_interval for sd in (BOOT_SEED, 1))
            close_ok = close_ok and abs(ci.low - lo) <= 1e-3 and abs(ci.high - hi) <= 1e-3
            same += verdict(x, yv, lo, hi) == verdict(x, yv, ci1.low, ci1.high)
    check("bootstrap interval ends = scipy.stats.bootstrap with the same seed 2026, 18 intervals (tol 1e-3)", close_ok)
    check("verdicts with scipy.stats.bootstrap seed 1 = verdicts here, all 18 (exact)", same == 18)

    # 8. fresh replicate: series 50 to 99, same recipe, same rule, same 18 verdicts
    tr_r, te_r = build(seeds=range(50, 100))
    tab_r = mase_table(tr_r, te_r, forecast(tr_r))
    same_r = 0
    for cond in CONDITIONS:
        g, gr = tab[tab.cond == cond], tab_r[tab_r.cond == cond]
        for x, yv in [("AutoETS", "AutoARIMA"), ("SeasonalNaive", "AutoETS"), ("SeasonalNaive", "AutoARIMA")]:
            _, lo, hi = paired(g[x].to_numpy() - g[yv].to_numpy())
            _, lo_r, hi_r = paired(gr[x].to_numpy() - gr[yv].to_numpy())
            same_r += verdict(x, yv, lo, hi) == verdict(x, yv, lo_r, hi_r)
    check("replicate, series 50 to 99: all 18 verdicts = verdicts of series 0 to 49 (exact)", same_r == 18)

    print("\n== 검증 ==")
    print("\n".join(verdicts))
    if failed:
        print(f"{len(failed)} check(s) failed")
        sys.exit(1)


def main():
    train, test = build()
    fc = forecast(train)
    tab = mase_table(train, test, fc)
    report(tab)
    verify(train, test, fc, tab)


if __name__ == "__main__":
    main()
