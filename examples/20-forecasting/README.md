# Card 20: Demand / volume forecasting

Next quarter's volume sets staffing and material orders, yet the forecasts keep missing; a complex model is not
always better, and the first bar is the simple "same month last year" forecast. The card generates six families of
monthly series (50 series each), forecasts 12 months with SeasonalNaive, AutoETS and AutoARIMA, and scores them by
MASE with a paired bootstrap rule fixed before the run.

## Model

This is statistical forecasting, not an optimisation model. Months $t = 0, \dots, 131$; series $i$ draws the same
noise $z_t$ (seed $i$) in every family. Each family changes one thing from the baseline:

$$
\begin{aligned}
s(t) &= \sin \frac{2 \pi t}{12} + 0.3 \cos \frac{4 \pi t}{12}, \quad z_t \sim N(0, 1) && \text{(season, noise)} \\
y^{(a)}_t &= 200 + 2t + 40 s(t) + 5 z_t && \text{(a baseline)} \\
y^{(b)}_t &= 200 + 2t + 40 s(t) + 25 z_t && \text{(b high noise)} \\
y^{(c)}_t &= (200 + 2t) \bigl( 1 + 0.2 s(t) \bigr) + 5 z_t && \text{(c growing season)} \\
y^{(d)}_t &= y^{(a)}_t - 80 \cdot \mathbf{1}[t \ge 114] && \text{(d level shift)} \\
y^{(e)} &= \bigl( y^{(a)}_t \bigr)_{t = 84, \dots, 131} && \text{(e short history)} \\
y^{(f)}_t &= 200 + 2t + 5 z_t && \text{(f no season)}
\end{aligned}
$$

The last 12 months are held out; the history is 120 months (36 in family e), and the level shift starts 6 months
before the forecast origin. The three methods (season length 12), with $y_1, \dots, y_T$ the history:

$$
\begin{aligned}
\hat y^{\mathrm{SN}}_{T+h} &= y_{T+h-12}, \quad h = 1, \dots, 12 && \text{(SeasonalNaive)} \\
\ell_t &= \ell_{t-1} + b_{t-1} + \alpha e_t, \quad b_t = b_{t-1} + \beta e_t, \quad s_t = s_{t-12} + \gamma e_t && \text{(ETS(A,A,A) states)} \\
y_t &= \ell_{t-1} + b_{t-1} + s_{t-12} + e_t && \text{(ETS(A,A,A) observation)} \\
\phi(B) \Phi(B^{12}) (1 - B)^d (1 - B^{12})^D y_t &= c + \theta(B) \Theta(B^{12}) \varepsilon_t && \text{(seasonal ARIMA)}
\end{aligned}
$$

AutoETS picks the error, trend and season forms of exponential smoothing; the additive form ETS(A,A,A) is written
above, states and observation. In family c it chose the multiplicative form ETS(M,A,M), whose observation is
$y_t = (\ell_{t-1} + b_{t-1}) s_{t-12} (1 + e_t)$; the card does not write out that form's state updates. AutoARIMA
picks the orders of the seasonal ARIMA ($B$ is the backshift operator). The error measure and the verdict rule:

$$
\begin{aligned}
\mathrm{MASE}_i &= \frac{\frac{1}{12} \sum_{h=1}^{12} \lvert y_{T+h} - \hat y_{T+h} \rvert}{\frac{1}{T - 12} \sum_{t=13}^{T} \lvert y_t - y_{t-12} \rvert} && \text{(error, per series)} \\
d_i &= \mathrm{MASE}_i(X) - \mathrm{MASE}_i(Y) && \text{(paired difference)} \\
\text{verdict} &= \begin{cases} X \text{ better} & \text{if } hi \lt 0 \\ Y \text{ better} & \text{if } lo \gt 0 \\ \text{no distinguishable difference} & \text{otherwise} \end{cases}
\end{aligned}
$$

where $[lo, hi]$ is the 95 % percentile bootstrap interval of the median of $d_i$ over the 50 series of a family
(2000 resamples, seed 2026). The rule is applied to AutoETS vs AutoARIMA and to SeasonalNaive vs each Auto model.

`model.py` fits all 300 series in one statsforecast 2.1.1 call (`StatsForecast(..., n_jobs=-1).forecast`) and
computes MASE and the bootstrap with NumPy and pandas.

## Run

```
bash run.sh            # prints what output.txt holds
uv run --python 3.12 --with-requirements requirements.txt python check.py | diff - check_output.txt   # independent checks against the stored output
```

## Result

- AutoETS is better than AutoARIMA under b, c, d and e (e.g. d: median -0.127, 95 % interval [-0.229, -0.052]); no
  distinguishable difference under a ([-0.009, 0.001]) and f ([-0.005, 0.003]).
- SeasonalNaive loses to both Auto models in all six families ("baseline beats a model: no").
- Median MASE SeasonalNaive / AutoETS / AutoARIMA: a 0.963 / 0.184 / 0.184; d (level shift) 1.559 / 0.410 / 0.576.

## Checked by

The generator retyped by hand, a second forecast path (fit + predict), MASE by utilsforecast (largest difference
4.4e-16) and by hand, scipy.stats.bootstrap, and a fresh replicate (seeds 50 to 99) all agree; the replicate gives the
same verdicts. The verdicts hold for these generated families only, not for plant data. See [VERIFY.md](VERIFY.md)
and `check_output.txt`.

## More

- Summary (Korean): [../../summaries/20.md](../../summaries/20.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
