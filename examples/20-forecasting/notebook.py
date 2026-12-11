# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # 카드 20. 수요와 물량 예측 (statsforecast)
#
# 이 노트북은 요약(`summaries/20.md`)을 실행 가능한 형태로 보여 줍니다.
# 설명 글은 요약의 문장 그대로이고, 코드는 같은 폴더의 `model.py`와 같은 계산입니다.
# 숫자는 생성한 시계열의 값이며 실제 데이터가 아닙니다. 실험 전체를 다시 돌리는 데 시간이 걸립니다.

# %% [markdown]
# ## 문제
#
# 다음 분기 물량이 인력과 자재 발주를 정합니다. 그런데 예측이 계속 빗나갑니다. 정해야 할 것은 어떤 예측 방법을 믿을지입니다. 복잡한 모델이 항상 낫지는 않습니다. 작년 같은 달의 값을 그대로 쓰는 단순한 방법을 먼저 이겨야 합니다. 예측 오차는 안전 재고와 설비 용량 계산의 입력이기도 합니다.

# %% [markdown]
# ## 모델
#
# - 데이터: 생성한 월별 시계열만 씁니다. 내려받은 파일도, 라이선스도, 회사 데이터도 없습니다.
# - 여섯 조건(condition): 기준 조건에서 한 가지만 바꿉니다. t는 0부터 131까지의 월 번호, season(t) = sin(2π t/12) + 0.3 cos(4π t/12), z는 표준정규 잡음입니다.
#   - (a) 기준(baseline): 200 + 2t + 40 season(t) + 5z. 이력은 10년(120개월)입니다. 추세가 안정적이고, 연간 계절 변동의 크기가 일정하며(additive), 잡음이 작습니다.
#   - (b) 큰 잡음: 잡음의 표준편차를 5에서 25로 키웁니다.
#   - (c) 커지는 계절 변동: (200 + 2t)(1 + 0.2 season(t)) + 5z. 계절 변동의 크기가 수준(level)에 비례합니다(multiplicative seasonality).
#   - (d) 수준 이동(level shift): 예측 시작 6개월 전부터 수준이 80 낮아지고 그대로 유지됩니다. 구조 변화(structural break)입니다.
#   - (e) 짧은 이력: 기준 시계열의 마지막 3년(36개월)만 모델에 줍니다.
#   - (f) 계절 없음: 200 + 2t + 5z.
# - 시계열 수: 조건마다 독립 시계열 50개(seed 0~49)입니다. 시계열 i는 모든 조건에서 같은 잡음 z(seed i)를 씁니다. 시계열 수는 실행 전에 정했고, 결과를 본 뒤 바꾸지 않았습니다.
# - 분할: 이력으로 학습하고 이어지는 12개월을 떼어 둡니다(hold-out). 예측 시작 시점은 하나입니다. 수준 이동과 짧은 이력은 예측 시작 시점을 기준으로 정의했으므로, 시작 시점을 더 이른 달로 옮기는 rolling origin은 쓰지 않았습니다. 시작 시점을 12개월 더 이른 시점으로 옮기면 수준 이동이 시험 구간 안으로 들어가 조건이 바뀝니다.
# - 세 방법(계절 길이 12):
#   - SeasonalNaive: 같은 달의 작년 값을 그대로 씁니다(기준 예측).
#   - AutoETS: exponential smoothing 계열에서 형태를 자동으로 고릅니다.
#   - AutoARIMA: 계절 ARIMA의 차수를 자동으로 고릅니다.
# - 300개 시계열을 StatsForecast 한 번의 호출로 병렬 처리합니다(`n_jobs=-1`).
# - 오차: 시계열마다 MASE = 떼어 둔 12개월의 MAE / 이력 구간에서 seasonal naive가 낸 평균 절대 오차(mean |y[t] - y[t-12]|). MASE가 1보다 작으면 이력 구간의 기준 예측보다 오차가 작습니다.
# - 판정 규칙(결과를 보기 전에 `model.py`에 적어 두었습니다): 조건마다 시계열별 차이 d = MASE(X) - MASE(Y)를 구합니다(paired). d의 중앙값과, 시계열을 2000번 복원 추출한 percentile bootstrap 95% 구간(seed 2026)을 냅니다. 구간이 0을 포함하지 않을 때만 "이 조건에서 X가 Y보다 낫다"고 씁니다. 구간의 상한이 0보다 작으면 X가, 하한이 0보다 크면 Y가 낫습니다. 구간이 0을 포함하면 "이 조건에서 구별할 수 있는 차이가 없다"고 씁니다. 기준 예측이 각 Auto 모델을 이기는지도 같은 규칙으로 판정합니다.
# - OR 분류: 통계적 예측(forecasting). 최적화 모델이 아닙니다.
#
# ### 입력 자료
# 단위는 임의입니다. $t$는 월 번호(0부터 131), 시계열은 조건마다 50개입니다.
#
# | 조건 | 수준과 추세 | 계절 진폭 $A$ | 잡음 표준편차 $\sigma$ | 모델에 주는 이력 (개월) | 그 밖에 |
# |---|---|---:|---:|---:|---|
# | (a) 기준 | $200 + 2t$ | 40 | 5 | 120 | |
# | (b) 큰 잡음 | $200 + 2t$ | 40 | 25 | 120 | |
# | (c) 커지는 계절 변동 | $200 + 2t$ | 수준의 20% | 5 | 120 | 계절이 수준에 곱해짐 |
# | (d) 수준 이동 | $200 + 2t$ | 40 | 5 | 120 | $t \ge 114$에서 $-80$ |
# | (e) 짧은 이력 | $200 + 2t$ | 40 | 5 | 36 | 마지막 48개월만 사용 |
# | (f) 계절 없음 | $200 + 2t$ | 0 | 5 | 120 | |
#
# ### 수식
# 이 카드는 최적화 모델이 아니라 예측 실험이므로, 수식은 시계열 생성식, 세 예측 모델의 식, 오차 지표, 판정 규칙입니다.
#
# $$
# \begin{aligned}
# s(t) &= \sin\frac{2\pi t}{12} + 0.3\cos\frac{4\pi t}{12}, \quad z_t \sim N(0, 1) && \text{(season, noise)} \\
# y^{(a)}_t &= 200 + 2t + 40\, s(t) + 5 z_t && \text{(a baseline)} \\
# y^{(b)}_t &= 200 + 2t + 40\, s(t) + 25 z_t && \text{(b high noise)} \\
# y^{(c)}_t &= (200 + 2t)\left(1 + 0.2\, s(t)\right) + 5 z_t && \text{(c growing season)} \\
# y^{(d)}_t &= y^{(a)}_t - 80 \cdot \mathbf{1}[t \ge 114] && \text{(d level shift)} \\
# y^{(e)} &= \left(y^{(a)}_t\right)_{t = 84, \dots, 131} && \text{(e short history)} \\
# y^{(f)}_t &= 200 + 2t + 5 z_t && \text{(f no season)} \\
# \hat y^{\mathrm{SN}}_{T+h} &= y_{T+h-12}, \quad h = 1, \dots, 12 && \text{(SeasonalNaive)} \\
# \ell_t &= \ell_{t-1} + b_{t-1} + \alpha e_t, \quad b_t = b_{t-1} + \beta e_t, \quad s_t = s_{t-12} + \gamma e_t && \text{(ETS(A,A,A) states)} \\
# y_t &= \ell_{t-1} + b_{t-1} + s_{t-12} + e_t && \text{(ETS(A,A,A) observation)} \\
# y_t &= \left(\ell_{t-1} + b_{t-1}\right) s_{t-12} \left(1 + e_t\right) && \text{(ETS(M,A,M) observation)} \\
# \phi(B)\,\Phi(B^{12})\,(1 - B)^d (1 - B^{12})^D\, y_t &= c + \theta(B)\,\Theta(B^{12})\, \varepsilon_t && \text{(seasonal ARIMA)} \\
# \mathrm{MASE}_i &= \frac{\frac{1}{12} \sum_{h=1}^{12} \left| y_{T+h} - \hat y_{T+h} \right|}{\frac{1}{T-12} \sum_{t=13}^{T} \left| y_t - y_{t-12} \right|} && \text{(error, per series } i \text{)} \\
# d_i &= \mathrm{MASE}_i(X) - \mathrm{MASE}_i(Y) && \text{(paired difference)} \\
# \text{verdict} &= \begin{cases} X \text{ better} & \text{if } hi < 0 \\ Y \text{ better} & \text{if } lo > 0 \\ \text{no difference} & \text{otherwise} \end{cases} && \text{(} [lo, hi] \text{: 95 \% bootstrap interval of } \mathrm{median}(d_i) \text{)}
# \end{aligned}
# $$
#
# 여기서
# - $y_t$는 월 $t$의 값, $z_t$는 표준정규 잡음, $s(t)$는 계절 모양, $\mathbf{1}[\cdot]$는 조건이 참이면 1인 지시 함수입니다. 시계열 $i$는 모든 조건에서 같은 $z$(씨앗 $i$)를 씁니다.
# - $T$는 모델에 준 이력의 마지막 월, $h$는 예측 길이(개월), $\hat y$는 예측값입니다. MASE의 분모는 이력 구간에서 seasonal naive가 낸 평균 절대 오차입니다.
# - ETS는 수준 $\ell_t$, 추세 $b_t$, 계절 $s_t$ 상태를 오차 $e_t$로 갱신하는 지수평활 모델이고 $\alpha, \beta, \gamma$는 평활 모수입니다. AutoETS는 오차, 추세, 계절의 형태를 자동으로 고릅니다. 검증에서 확인하는 형태는 (c)에서 고른 곱셈형 ETS(M,A,M)이며, 그 식을 위에 함께 적었습니다.
# - 계절 ARIMA의 $B$는 한 달 뒤로 미는 연산자, $\phi, \Phi, \theta, \Theta$는 자기회귀와 이동평균 다항식, $d, D$는 차분 횟수입니다. AutoARIMA가 차수를 고릅니다.
# - $X, Y$는 비교하는 두 방법, $lo, hi$는 중앙값의 95% 구간입니다. 아래 코드의 `series()`가 생성식, `StatsForecast(models=...)`가 세 방법, 표를 만드는 셀이 MASE, `paired()`와 `verdict()`가 마지막 두 줄을 구현합니다.

# %%
import warnings
warnings.filterwarnings("ignore")      # 진행 막대 경고를 숨김
import sys
import numpy as np, pandas as pd
from statsforecast import StatsForecast
from statsforecast.models import SeasonalNaive, AutoETS, AutoARIMA

N_SERIES, HISTORY, HOLDOUT, SHORT, SEASON = 50, 120, 12, 36, 12
MODELS = ["SeasonalNaive", "AutoETS", "AutoARIMA"]
CONDITIONS = {"a": "기준", "b": "큰 잡음", "c": "커지는 계절 변동",
              "d": "수준 이동", "e": "짧은 이력", "f": "계절 없음"}
DATES = pd.date_range("2015-01-01", periods=HISTORY + HOLDOUT, freq="MS")


def season(t):
    return np.sin(2 * np.pi * t / 12) + 0.3 * np.cos(4 * np.pi * t / 12)


def series(cond, i):
    """조건 cond, 시계열 i의 이력과 떼어 둘 12개월(같은 i는 모든 조건에서 같은 잡음 z)."""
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
        y = y - 80 * (t >= HISTORY - 6)      # 예측 시작 6개월 전부터 수준이 낮아짐
    if cond == "e":
        y = y[-(SHORT + HOLDOUT):]           # 마지막 3년만 모델에 줌
    return y


# 시계열 id는 'd-07'처럼 조건-번호. 마지막 12개월을 떼어 둔다(hold-out).
frames = []
for cond in CONDITIONS:
    for i in range(N_SERIES):
        y = series(cond, i)
        frames.append(pd.DataFrame({"unique_id": f"{cond}-{i:02d}", "ds": DATES[-len(y):], "y": y}))
df = pd.concat(frames, ignore_index=True)
last = df.groupby("unique_id").ds.transform("max")
cut = last - pd.DateOffset(months=HOLDOUT)
train, test = df[df.ds <= cut].reset_index(drop=True), df[df.ds > cut].reset_index(drop=True)
print("시계열 수:", train.unique_id.nunique())

# %% [markdown]
# 다음 셀은 300개 시계열을 StatsForecast 한 번의 호출로 예측합니다. 세 방법 모두 계절 길이는 12입니다.

# %%
models = [SeasonalNaive(season_length=SEASON), AutoETS(season_length=SEASON), AutoARIMA(season_length=SEASON)]
fc = StatsForecast(models=models, freq="MS", n_jobs=-1).forecast(df=train, h=HOLDOUT)

# %% [markdown]
# 다음 셀은 시계열마다 MASE를 계산합니다. 분모는 이력 구간에서 seasonal naive가 낸 평균 절대 오차입니다.

# %%
fc = fc.merge(test, on=["unique_id", "ds"]).sort_values(["unique_id", "ds"])
rows = []
for uid, g in fc.groupby("unique_id", sort=True):
    h = train.loc[train.unique_id == uid, "y"].to_numpy()
    scale = np.mean(np.abs(h[SEASON:] - h[:-SEASON]))     # 이력 구간의 seasonal naive 오차
    rows.append({"unique_id": uid, "cond": uid[0],
                 **{m: np.mean(np.abs(g.y.to_numpy() - g[m].to_numpy())) / scale for m in MODELS}})
tab = pd.DataFrame(rows)

# %% [markdown]
# ## 도구와 버전
#
# - statsforecast 2.1.1(Nixtla), utilsforecast 0.2.17, scipy 1.18.1, numpy 2.5.4, pandas 2.3.3, Python 3.12.12. statsforecast 라이선스는 Apache-2.0입니다(작성 때의 solver 조사 기준).
# - 설치: `pip install statsforecast`. 예제는 `bash run.sh`로 돌립니다. run.sh는 `uv run --python 3.12 --with-requirements requirements.txt python model.py`를 실행합니다. requirements.txt는 바꾸지 않았습니다. 이 스크립트가 쓰지 않는 패키지(simpy, ortools)도 들어 있습니다. 카드 18과 15가 같은 환경 목록을 씁니다.
# - 검증 스크립트 `check.py`는 utilsforecast와 scipy를 씁니다.
# - 실행 시간: 실험 전체(300개 시계열, 세 방법)가 CPU 18코어에서 10.45~11.06초 걸렸습니다. 검증 스크립트는 34.71~36.45초입니다.

# %% [markdown]
# ## 결과
#
# 조건마다 시계열 50개의 결과입니다. 방법마다 MASE 중앙값, 10~90 백분위 범위, 세 방법 중 MASE가 가장 작았던 시계열의 비율을 적습니다. 짝지은 차이는 중앙값과 95% bootstrap 구간입니다. 차이가 음수이면 앞에 쓴 방법의 오차가 작습니다.
#
# 결론은 다음과 같습니다. 생성한 여섯 조건에만 해당합니다.
# - AutoETS가 AutoARIMA보다 낫다고 판정된 조건은 (b) 큰 잡음, (c) 커지는 계절 변동, (d) 수준 이동, (e) 짧은 이력의 네 가지입니다. 네 조건 모두 구간이 0을 포함하지 않습니다.
# - (a) 기준과 (f) 계절 없음에서는 구별할 수 있는 차이가 없습니다.
# - AutoARIMA가 AutoETS보다 낫다고 판정된 조건은 없습니다.
# - 기준 예측(SeasonalNaive)은 여섯 조건 모두에서 두 Auto 모델에 졌습니다. 기준 예측이 이긴 조건은 없습니다.
# - 차이의 크기는 조건마다 다릅니다. (d)에서 -0.127, (c)에서 -0.068로 크고, (b)에서 -0.032, (e)에서 -0.016으로 작습니다.
#
# ### (a) 기준
# - SeasonalNaive: 중앙값 0.963, 10~90 백분위 0.877~1.098, 가장 작았던 비율 0%.
# - AutoETS: 중앙값 0.184, 0.148~0.221, 60%.
# - AutoARIMA: 중앙값 0.184, 0.149~0.224, 40%.
# - AutoETS - AutoARIMA: 중앙값 -0.005, 구간 [-0.009, 0.001]. 구간이 0을 포함하므로 이 조건에서 구별할 수 있는 차이가 없습니다.
# - SeasonalNaive - AutoETS는 0.787 [0.741, 0.815], SeasonalNaive - AutoARIMA는 0.780 [0.738, 0.821]입니다. 두 Auto 모델이 기준 예측보다 낫습니다.
#
# ### (b) 큰 잡음
# - SeasonalNaive: 중앙값 0.965, 0.764~1.293, 4%.
# - AutoETS: 중앙값 0.633, 0.516~0.773, 70%.
# - AutoARIMA: 중앙값 0.680, 0.546~0.846, 26%.
# - AutoETS - AutoARIMA: 중앙값 -0.032, 구간 [-0.042, -0.011]. 이 조건에서 AutoETS가 AutoARIMA보다 낫습니다.
# - SeasonalNaive - AutoETS는 0.338 [0.258, 0.411], SeasonalNaive - AutoARIMA는 0.276 [0.219, 0.361]입니다. 잡음이 커지면 두 Auto 모델의 MASE 중앙값이 기준 조건의 0.184에서 0.633과 0.680으로 커지고, 기준 예측과의 차이가 줄어듭니다. 그래도 두 모델이 기준 예측보다 낫습니다.
#
# ### (c) 커지는 계절 변동
# - SeasonalNaive: 중앙값 0.963, 0.877~1.097, 0%.
# - AutoETS: 중앙값 0.194, 0.157~0.229, 88%.
# - AutoARIMA: 중앙값 0.256, 0.195~0.340, 12%.
# - AutoETS - AutoARIMA: 중앙값 -0.068, 구간 [-0.085, -0.045]. 이 조건에서 AutoETS가 AutoARIMA보다 낫습니다.
# - SeasonalNaive - AutoETS는 0.772 [0.733, 0.798], SeasonalNaive - AutoARIMA는 0.692 [0.677, 0.745]입니다.
# - AutoETS는 50개 모두에서 곱셈형 계절을 가진 ETS(M,A,M)를 골랐습니다. 생성식과 같은 형태입니다. AutoARIMA가 가장 많이 고른 차수는 (1,0,0)(1,1,0)[12]로 19개였습니다. AutoARIMA는 로그 변환 없이 차분(differencing)으로 계절을 다룹니다. 이것이 차이의 원인일 수 있다는 것은 추정입니다. 이 예제는 원인을 따로 시험하지 않았습니다.
#
# ### (d) 수준 이동
# - SeasonalNaive: 중앙값 1.559, 1.473~1.640, 0%.
# - AutoETS: 중앙값 0.410, 0.185~0.664, 66%.
# - AutoARIMA: 중앙값 0.576, 0.315~0.893, 34%.
# - AutoETS - AutoARIMA: 중앙값 -0.127, 구간 [-0.229, -0.052]. 이 조건에서 AutoETS가 AutoARIMA보다 낫습니다. 여섯 조건 중 차이가 가장 큽니다. 두 Auto 모델의 10~90 백분위 범위도 여섯 조건 중 가장 넓습니다.
# - SeasonalNaive - AutoETS는 1.151 [1.050, 1.218], SeasonalNaive - AutoARIMA는 1.018 [0.920, 1.076]입니다.
# - 기준 예측의 MASE 중앙값은 1보다 큽니다. 시험 구간 첫 6개월의 예측에는 이동 전의 작년 값이 쓰이므로, 그 6개월의 오차가 커집니다.
#
# ### (e) 짧은 이력
# - SeasonalNaive: 중앙값 0.968, 0.863~1.087, 0%.
# - AutoETS: 중앙값 0.205, 0.162~0.260, 74%.
# - AutoARIMA: 중앙값 0.222, 0.180~0.303, 26%.
# - AutoETS - AutoARIMA: 중앙값 -0.016, 구간 [-0.035, -0.007]. 이 조건에서 AutoETS가 AutoARIMA보다 낫습니다. 다만 차이가 작고, 구간의 상한 -0.007이 0에 가깝습니다.
# - SeasonalNaive - AutoETS는 0.780 [0.732, 0.798], SeasonalNaive - AutoARIMA는 0.736 [0.715, 0.783]입니다.
#
# ### (f) 계절 없음
# - SeasonalNaive: 중앙값 0.963, 0.877~1.098, 0%.
# - AutoETS: 중앙값 0.180, 0.140~0.206, 46%.
# - AutoARIMA: 중앙값 0.175, 0.134~0.213, 54%.
# - AutoETS - AutoARIMA: 중앙값 0.000, 구간 [-0.005, 0.003]. 이 조건에서 구별할 수 있는 차이가 없습니다.
# - SeasonalNaive - AutoETS는 0.799 [0.750, 0.833], SeasonalNaive - AutoARIMA는 0.802 [0.755, 0.834]입니다.
# - 계절 길이 12를 주었지만 AutoETS는 50개 중 46개에서 계절이 없는 ETS(A,A,N)를 골랐습니다.
#
# 정리하면, 생성한 조건에서는 계절 변동이 수준과 함께 커지거나, 예측 직전에 수준이 바뀌거나, 잡음이 크거나, 이력이 짧을 때 AutoETS의 오차가 AutoARIMA보다 작았습니다. 추세와 계절이 안정적이고 잡음이 작을 때, 그리고 계절이 없을 때는 두 방법을 구별할 수 없었습니다. 두 방법 모두 여섯 조건에서 기준 예측보다 나았습니다.

# %% [markdown]
# 다음 셀은 판정 규칙을 코드로 적은 것입니다. 시계열별 차이 d의 중앙값과 percentile bootstrap 95% 구간(2000번 복원 추출, seed 2026)을 구하고, 구간이 0을 포함하지 않을 때만 어느 쪽이 낫다고 씁니다. 이어서 조건마다 방법별 표와 짝지은 차이를 출력합니다.

# %%
N_BOOT, BOOT_SEED = 2000, 2026


def paired(d):
    """짝지은 차이의 중앙값과 95% percentile bootstrap 구간."""
    idx = np.random.default_rng(BOOT_SEED).integers(0, len(d), size=(N_BOOT, len(d)))
    lo, hi = np.percentile(np.median(d[idx], axis=1), [2.5, 97.5])
    return np.median(d), lo, hi


def verdict(x, y, lo, hi):
    if hi < 0:
        return f"{x} is better than {y} under this condition"
    if lo > 0:
        return f"{y} is better than {x} under this condition"
    return "no distinguishable difference under this condition"


for cond, label in CONDITIONS.items():
    g = tab[tab.cond == cond]
    best = g[MODELS].to_numpy().argmin(axis=1)          # 세 방법 중 MASE가 가장 작은 방법
    print(f"({cond}) {label}")
    print("    model          median MASE    p10    p90   best on")
    for k, m in enumerate(MODELS):
        p10, med, p90 = np.percentile(g[m], [10, 50, 90])
        print(f"    {m:14s} {med:11.3f} {p10:6.3f} {p90:6.3f} {100 * np.mean(best == k):6.0f} %")
    for x, y in [("AutoETS", "AutoARIMA"), ("SeasonalNaive", "AutoETS"), ("SeasonalNaive", "AutoARIMA")]:
        med, lo, hi = paired(g[x].to_numpy() - g[y].to_numpy())
        print(f"    {x + ' - ' + y:26s} median {med:7.3f}  95 % interval [{lo:7.3f}, {hi:7.3f}]  -> {verdict(x, y, lo, hi)}")
    print()

# %% [markdown]
# ## 직접 바꿔 보기
#
# 아래 셀은 한 조건에서 AutoETS - AutoARIMA의 짝지은 bootstrap을 다시 합니다. 기본값은 (d) 수준 이동이고, 중앙값 -0.127, 구간 [-0.229, -0.052]가 나옵니다. `cond`를 바꿔 보세요(a부터 f).

# %%
cond = "d"                    # 조건 a~f 중 하나
g = tab[tab.cond == cond]
med, lo, hi = paired(g["AutoETS"].to_numpy() - g["AutoARIMA"].to_numpy())
print(f"({cond}) AutoETS - AutoARIMA: 중앙값 {med:.3f}, 구간 [{lo:.3f}, {hi:.3f}]")

# %% [markdown]
# ## 검증
#
# - 생성식: `check.py`가 생성식을 다시 입력해 seed 7 시계열을 만들었습니다. 여섯 조건 모두 `model.py`와의 차이가 0.0입니다.
# - 예측: StatsForecast의 다른 호출 경로(fit 다음 predict)로 다시 예측했습니다. 300개 시계열, 세 방법 모두 차이가 0.0입니다.
# - MASE: utilsforecast의 `mase`로 300개 시계열을 다시 계산했습니다. 최대 차이는 4.4e-16으로 부동소수점 반올림 수준입니다.
# - 손계산(numpy), 시계열 d-00: 이력 120개월, 분모(scale) 25.3129. SeasonalNaive MAE 36.1607, MASE 1.428550. AutoETS MAE 7.8019, MASE 0.308218. AutoARIMA MAE 17.2736, MASE 0.682406. 손계산, `model.py`, utilsforecast의 값이 소수 여섯째 자리까지 같습니다. SeasonalNaive의 예측이 이력의 마지막 12개월과 같다는 것도 확인했습니다.
# - 잡음 없는 순수 계절 시계열(200 + 40 season(t)): seasonal naive의 hold-out MAE는 1.089e-13으로, 부동소수점 반올림 수준의 0입니다. 그러나 MASE의 분모도 5.395e-14로 0입니다. 따라서 MASE는 0/0이 되어 정의되지 않습니다. 계산된 비율 2.020은 반올림 오차끼리의 비율이라 의미가 없습니다. "seasonal naive의 MASE가 0에 가깝다"는 기대는 이 MASE 정의로는 확인할 수 없습니다. 확인한 것은 오차 자체가 0이라는 점입니다.
# - 같은 시계열에 표준편차 5의 잡음을 더한 50개(seed 0~49)에서는 seasonal naive MASE 중앙값이 1.085입니다. 분자와 분모가 모두 잡음이므로 1 근처라는 기대와 맞습니다.
# - (a)와 (f)의 SeasonalNaive 값(0.963, 0.877~1.098)은 같습니다. 덧셈형 계절은 y[t] - y[t-12]에서 지워지고 두 조건이 같은 잡음을 쓰므로, 예상한 결과입니다.
# - bootstrap: scipy.stats.bootstrap(percentile, 2000번)에 같은 seed 2026을 주면 18개 구간이 소수 셋째 자리까지 같습니다. 같은 추출 순서를 쓰는 것으로 보입니다(추정, scipy 코드는 확인하지 않음). 다른 seed 1을 주면 구간 끝이 최대 0.019 움직였고((d)의 SeasonalNaive - AutoARIMA 하한, 0.920 대 0.901), 18개 판정이 모두 같았습니다.
# - 재현: 새 seed 50~99로 같은 실험을 다시 했습니다. AutoETS - AutoARIMA는 (a) -0.005 [-0.009, 0.001], (b) -0.028 [-0.062, -0.004], (c) -0.067 [-0.085, -0.057], (d) -0.187 [-0.261, -0.102], (e) -0.022 [-0.039, -0.006], (f) 0.000 [-0.003, 0.002]입니다. 여섯 판정이 본 실험과 모두 같습니다. 기준 예측이 두 모델에 진다는 판정 12개도 모두 같습니다.
# - 결정성: `bash run.sh`를 세 번 돌렸고 출력이 같았습니다. `check_examples.py --only 20`을 두 번 돌려 두 번 모두 PASS였습니다.
#
# 아래 셀은 이 검사들을 `PASS`/`FAIL` 한 줄씩으로 다시 돌립니다. 숫자 검사는 허용오차를 줄에 적고 잔차는 찍지 않습니다(기계마다 달라서입니다). 하나라도 어긋나면 FAIL을 찍고 비정상 종료합니다. 같은 검사에 씨앗 재현, 시계열 수와 월 수를 세는 보존 계수 검사가 더해집니다. 씨앗 50부터 99까지의 재현을 위해 시계열 생성부터 예측까지 한 번 더 돌리므로 이 셀은 20초쯤 걸립니다.

# %%
def build(seeds=range(N_SERIES)):
    """조건 여섯 개 x 시계열 seeds: 이력과 떼어 둔 12개월(위 셀과 같은 계산)."""
    frames = []
    for cond in CONDITIONS:
        for i in seeds:
            y = series(cond, i)
            frames.append(pd.DataFrame({"unique_id": f"{cond}-{i:02d}", "ds": DATES[-len(y):], "y": y}))
    d = pd.concat(frames, ignore_index=True)
    cut = d.groupby("unique_id").ds.transform("max") - pd.DateOffset(months=HOLDOUT)
    return d[d.ds <= cut].reset_index(drop=True), d[d.ds > cut].reset_index(drop=True)


def forecast(tr):
    ms = [SeasonalNaive(season_length=SEASON), AutoETS(season_length=SEASON), AutoARIMA(season_length=SEASON)]
    return StatsForecast(models=ms, freq="MS", n_jobs=-1).forecast(df=tr, h=HOLDOUT)


def mase_table(tr, te, f):
    f = f.merge(te, on=["unique_id", "ds"]).sort_values(["unique_id", "ds"])
    out = []
    for uid, g in f.groupby("unique_id", sort=True):
        hh = tr.loc[tr.unique_id == uid, "y"].to_numpy()
        sc = np.mean(np.abs(hh[SEASON:] - hh[:-SEASON]))
        out.append({"unique_id": uid, "cond": uid[0], **{m: np.mean(np.abs(g.y.to_numpy() - g[m].to_numpy())) / sc for m in MODELS}})
    return pd.DataFrame(out)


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


verify(train, test, fc, tab)

# %% [markdown]
# ## 해석
# 위 독립 검사가 모두 통과했으므로 위의 표는 생성식, 예측 경로, 오차 계산, 판정 규칙 어느 쪽의 실수 때문이 아니라고 볼 수 있습니다. 그 위에서 읽을 내용은 하나입니다. 생성한 여섯 조건에서 AutoETS가 AutoARIMA보다 나쁜 조건은 없었고, 계절 변동이 수준과 함께 커지거나 예측 직전에 수준이 바뀐 조건에서는 분명히 나았습니다. 씨앗 50부터 99까지 새로 만든 시계열에서도 열여덟 판정이 모두 같았습니다. 다만 이 결론은 생성한 조건에만 해당하며 실제 데이터에는 옮길 수 없습니다.
# %% [markdown]
# 다음 셀은 시계열 d-00의 MASE를 numpy로 손계산합니다(검증 절의 손계산과 같습니다).

# %%
h = train.loc[train.unique_id == "d-00", "y"].to_numpy()
a = test[test.unique_id == "d-00"].y.to_numpy()
f = fc[fc.unique_id == "d-00"].sort_values("ds")
scale = np.mean(np.abs(h[SEASON:] - h[:-SEASON]))
print(f"분모(scale) {scale:.4f}")
for m in MODELS:
    mae = np.mean(np.abs(a - f[m].to_numpy()))
    print(f"{m}: MAE {mae:.4f}, MASE {mae / scale:.6f}")

# %% [markdown]
# ## 한계
#
# - 생성한 시계열만 씁니다. 결론은 여기 적은 여섯 조건과 그 크기(잡음 표준편차 25, 예측 시작 6개월 전의 수준 이동 80, 계절 크기 0.2 x 수준, 이력 36개월)에만 해당합니다. 크기를 바꿔 보지 않았으므로, 효과가 더 작거나 클 때 결론이 같은지는 알 수 없습니다.
# - 실제 시계열에서는 AutoETS와 AutoARIMA가 고르는 형태가 다를 수 있습니다. 이 예제는 실제 공장 데이터에 대해 아무것도 말하지 않습니다. 자기 데이터로 기준 예측부터 돌려 보십시오.
# - 이전 판의 단일 합성 시계열 결과와 공개 항공 승객 시계열 결과는 이 여섯 조건의 근거가 아닙니다. 두 결과는 각각 시계열 하나에서 나왔습니다.
# - MASE의 분모는 이력 구간의 seasonal naive 오차라서 조건마다, 시계열마다 다릅니다. 예를 들어 (d)의 분모에는 수준 이동이 들어 있습니다. 그래서 조건 사이의 MASE 크기는 조심해서 비교해야 합니다. 판정은 같은 시계열 안에서 짝지은 차이로 했습니다. 분모가 0에 가까운 시계열(잡음 없는 계절)에서는 MASE가 정의되지 않습니다.
# - 시계열은 조건마다 50개, 예측 시작 시점은 하나, 시험 구간은 12개월입니다. 구간이 0에 가까운 판정((a)의 상한 0.001, (e)의 상한 -0.007)은 시계열 수나 seed에 따라 바뀔 수 있습니다. 새 seed 재현에서는 바뀌지 않았습니다.
# - 판정은 중앙값 기준입니다. 평균이나 최악의 경우는 판정하지 않았습니다.
# - 예측 구간(불확실성의 폭)은 다루지 않았습니다. 점 예측의 오차만 봤습니다.
# - 새 고객 같은 사건은 어떤 예측도 알지 못합니다.
# - 단위는 임의입니다.

# %% [markdown]
# ## 교육자료
#
# - 제목: "Forecasting: Principles and Practice", 3판. 저자: Rob J Hyndman, George Athanasopoulos(Monash University).
# - URL: https://otexts.com/fpp3/ ("Free to read online"과 "Modified 05 December 2026"이 표시됨, 2026-12-11 확인).
# - 라이선스: 확인하지 못했습니다. 가져온 페이지에는 "© 2012– OTexts"와 "Free to read online"만 있고 CC 문구는 없었습니다. 링크로만 안내하고 인용은 짧게 합니다.
# - 가르치는 부분(장 페이지의 절 번호):
#   - 5.2절 "Some simple forecasting methods": https://otexts.com/fpp3/toolbox.html#sec-simple-methods
#   - 5.8절 "Evaluating point forecast accuracy"(학습과 시험 구간, MAE, MASE): https://otexts.com/fpp3/toolbox.html#sec-accuracy
#   - 8장 "Exponential smoothing"(8.1, 8.2, 8.3, 8.5절 ETS): https://otexts.com/fpp3/exponential-smoothing.html
#   - 9장 "ARIMA models"(9.9절 seasonal ARIMA, 9.10절 ARIMA와 ETS 비교): https://otexts.com/fpp3/arima.html
# - 이 책은 장마다 한 페이지입니다. 예전 절 주소(simple-methods.html, accuracy.html, expsmooth.html, seasonal-arima.html)는 지금 위 장 페이지로 넘어갑니다. 위 주소를 쓰십시오. 예제는 R(fable) 기반이고, 이 예제는 Python입니다.
# - 인용:
#   1. "For naïve forecasts, we simply set all forecasts to be the value of the last observation." (5.2절)
#   2. "A scaled error is less than one if it arises from a better forecast than the average one-step naïve forecast" (5.8절)
#   3. "the MAE is popular as it is easy to both understand and compute." (5.8절)
# - 이 예제의 MASE는 seasonal naive를 기준으로 합니다. 책의 설명은 one-step naive 기준 예를 보여 줍니다. 두 정의가 같은지는 확인하지 않았습니다.
