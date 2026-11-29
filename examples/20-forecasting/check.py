"""Independent checks for card 20.  Run from this folder:
    uv run --python 3.12 --with-requirements requirements.txt python check.py > check_output.txt
1 generator re-typed by hand; 2 forecasts by a second statsforecast path (fit + predict) and the model forms chosen;
3 MASE by utilsforecast for every series and by hand (numpy) for one; 4 noiseless pure-season series;
5 bootstrap intervals by scipy.stats.bootstrap (same seed, then another seed); 6 a fresh replicate (seeds 50..99) through the same rule."""
from collections import Counter
import numpy as np, pandas as pd
from scipy import stats
from statsforecast import StatsForecast
from statsforecast.models import SeasonalNaive, AutoETS, AutoARIMA
from utilsforecast.losses import mase as uf_mase
import model as M

PAIRS = [("AutoETS", "AutoARIMA"), ("SeasonalNaive", "AutoETS"), ("SeasonalNaive", "AutoARIMA")]


def models():
    return [SeasonalNaive(season_length=12), AutoETS(season_length=12), AutoARIMA(season_length=12)]


def main():
    # 1. generator: the recipe typed again from the docstring, seed 7
    t = np.arange(132); z = np.random.default_rng(7).standard_normal(132)
    s = np.sin(2 * np.pi * t / 12) + 0.3 * np.cos(4 * np.pi * t / 12)
    hand = {"a": 200 + 2 * t + 40 * s + 5 * z, "b": 200 + 2 * t + 40 * s + 25 * z, "c": (200 + 2 * t) * (1 + 0.2 * s) + 5 * z,
            "d": 200 + 2 * t + 40 * s + 5 * z - 80 * (t >= 114), "e": (200 + 2 * t + 40 * s + 5 * z)[-48:], "f": 200 + 2 * t + 5 * z}
    print("1 generator, seed 7, max |model - hand| per family:",
          {c: float(np.max(np.abs(M.series(c, 7) - hand[c]))) for c in hand})

    # 2. forecasts: model.forecast() (one forecast call) against fit() + predict(); chosen model forms
    train, test = M.build()
    fc = M.forecast(train)
    sf = StatsForecast(models=models(), freq="MS", n_jobs=-1).fit(train)
    fc2 = sf.predict(h=12).merge(fc, on=["unique_id", "ds"], suffixes=("_fp", ""))
    print("2 max |forecast() - fit()+predict()| per model:",
          {m: float(np.max(np.abs(fc2[m] - fc2[m + "_fp"]))) for m in M.MODELS})
    uids = list(sf.uids)
    for cond in M.CONDITIONS:
        rows = [k for k, u in enumerate(uids) if u.startswith(cond + "-")]
        ets = Counter(sf.fitted_[k, 1].model_["method"] for k in rows)
        ar = Counter("({},{},{})({},{},{})".format(*(lambda a: (a[0], a[5], a[1], a[2], a[6], a[3]))(sf.fitted_[k, 2].model_["arma"]))
                     for k in rows)
        print(f"  ({cond}) AutoETS forms {dict(ets.most_common(3))}; AutoARIMA orders {dict(ar.most_common(3))}")

    # 3. MASE: utilsforecast for every series, numpy by hand for one series
    tab = M.mase_table(train, test, fc).set_index("unique_id")
    uf = uf_mase(fc.merge(test, on=["unique_id", "ds"]), models=M.MODELS, seasonality=12, train_df=train).set_index("unique_id")
    print("3 max |model MASE - utilsforecast MASE| over 300 series:",
          {m: float(np.max(np.abs(tab[m] - uf.loc[tab.index, m]))) for m in M.MODELS})
    uid = "d-00"
    h = train.loc[train.unique_id == uid, "y"].to_numpy(); a = test.loc[test.unique_id == uid, "y"].to_numpy()
    f = fc[fc.unique_id == uid].sort_values("ds")
    scale = np.mean(np.abs(h[12:] - h[:-12]))
    print(f"  hand {uid}: history {len(h)} months, scale {scale:.4f}; seasonal naive by hand = last 12 history months:",
          bool(np.allclose(f.SeasonalNaive.to_numpy(), h[-12:])))
    for m in M.MODELS:
        mae = np.mean(np.abs(a - f[m].to_numpy()))
        print(f"    {m:14s} MAE {mae:8.4f}  MASE hand {mae / scale:.6f}  model {tab.loc[uid, m]:.6f}  utilsforecast {uf.loc[uid, m]:.6f}")

    # 4. noiseless pure season (no trend, no noise): seasonal naive must repeat the history exactly
    y = 200 + 40 * s
    d0 = pd.DataFrame({"unique_id": "pure", "ds": M.DATES, "y": y})
    tr0, te0 = d0.iloc[:120], d0.iloc[120:]
    f0 = StatsForecast(models=[SeasonalNaive(season_length=12)], freq="MS").forecast(df=tr0, h=12)
    mae0 = np.mean(np.abs(te0.y.to_numpy() - f0.SeasonalNaive.to_numpy())); sc0 = np.mean(np.abs(y[12:120] - y[:108]))
    with np.errstate(invalid="ignore", divide="ignore"):
        ratio = mae0 / sc0
    print(f"4 pure season, no noise: holdout MAE {mae0:.3e}, in-sample scale {sc0:.3e}, ratio {ratio:.3f}"
          " (both are float rounding: MASE is 0/0, undefined)")
    r = []
    for i in range(50):
        y2 = 200 + 40 * s + 5 * np.random.default_rng(i).standard_normal(132)
        r.append(np.mean(np.abs(y2[120:] - y2[108:120])) / np.mean(np.abs(y2[12:120] - y2[:108])))
    print(f"  pure season + noise sd 5, seeds 0..49: seasonal naive MASE median {np.median(r):.3f} (expected near 1)")

    # 5. bootstrap intervals by scipy.stats.bootstrap (its own resampling, so close, not equal)
    print("5 median paired difference, 95 % interval: model.py vs scipy.stats.bootstrap (percentile, 2000);"
          " scipy seed 2026 = same draws, seed 1 = other draws")
    tab = tab.reset_index()
    agree = 0
    for cond in M.CONDITIONS:
        g = tab[tab.cond == cond]
        for x, yv in PAIRS:
            d = g[x].to_numpy() - g[yv].to_numpy()
            med, lo, hi = M.paired(d)
            ci, ci1 = (stats.bootstrap((d,), np.median, n_resamples=2000, method="percentile",
                                       random_state=np.random.default_rng(seed)).confidence_interval for seed in (2026, 1))
            same = M.verdict(x, yv, lo, hi) == M.verdict(x, yv, ci1.low, ci1.high)
            agree += same
            print(f"  ({cond}) {x} - {yv}: {med:.3f} [{lo:.3f}, {hi:.3f}] vs scipy seed 2026 [{ci.low:.3f}, {ci.high:.3f}]"
                  f", seed 1 [{ci1.low:.3f}, {ci1.high:.3f}] {'same verdict' if same else 'VERDICT DIFFERS'}")
    print(f"  verdicts with scipy seed 1 agree on {agree} of {len(M.CONDITIONS) * len(PAIRS)}")

    # 6. fresh replicate: seeds 50..99, same recipe, same rule
    train_r, test_r = M.build(seeds=range(50, 100))
    tab_r = M.mase_table(train_r, test_r, M.forecast(train_r))
    print("6 replicate, seeds 50..99:")
    for cond in M.CONDITIONS:
        g = tab_r[tab_r.cond == cond]
        parts = []
        for x, yv in PAIRS:
            med, lo, hi = M.paired(g[x].to_numpy() - g[yv].to_numpy())
            parts.append(f"{x}-{yv} {med:.3f} [{lo:.3f}, {hi:.3f}] {M.verdict(x, yv, lo, hi).replace(' under this condition', '')}")
        print(f"  ({cond}) " + "\n      ".join(parts))


if __name__ == "__main__":
    main()
