# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 17 interactive WASM demo: newsvendor critical-ratio FormulaDAG and 6-period (s, S) inventory DP."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import numpy as np
    from scipy.stats import norm, poisson
    from wigglystuff import FormulaDAG, ObservablePlot, TangleLatex

    DEF_P, DEF_C, DEF_V = 10.0, 4.0, 1.0
    DEF_MU, DEF_SD = 100.0, 20.0
    DEF_T, DEF_K, DEF_CU, DEF_H, DEF_B, DEF_LAM = 6, 20.0, 2.0, 1.0, 5.0, 5.0
    DMAX = 25
    LO, HI = -40, 40
    X_GRID = np.arange(LO, HI + 1)

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "crimson": {"light": "#B52B2B", "dark": "#F27979"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def profit_normal(q: float, p: float, c: float, v: float, mu: float, sd: float) -> float:
        """Exact E[profit(Q)] under Normal(mu, sd^2) demand: p*E[min(D,Q)] + v*E[(Q-D)+] - c*Q."""
        z = (q - mu) / max(sd, 1e-6)
        phi = float(norm.pdf(z))
        cap = float(norm.cdf(z))
        e_min = mu * cap - sd * phi + q * (1.0 - cap)
        return float(p * e_min + v * (q - e_min) - c * q)

    def solve_newsvendor(p: float, c: float, v: float, mu: float, sd: float) -> dict:
        """Closed-form critical ratio and optimal order quantity."""
        cu_val = p - c
        co_val = c - v
        if cu_val <= 0 or co_val <= 0:
            return {"valid": False, "Cu": cu_val, "Co": co_val, "CR": 0.0, "Q_star": 0.0, "opt_profit": 0.0, "best_int": 0}
        cr = cu_val / (cu_val + co_val)
        q_star = max(0.0, float(mu + sd * norm.ppf(cr)))
        opt_profit = profit_normal(q_star, p, c, v, mu, sd)
        hi_int = max(200, int(np.ceil(mu + 4.5 * sd)))
        qs = np.arange(0, hi_int + 1, dtype=float)
        zs = (qs - mu) / max(sd, 1e-6)
        phis = norm.pdf(zs)
        caps = norm.cdf(zs)
        e_mins = mu * caps - sd * phis + qs * (1.0 - caps)
        profs = p * e_mins + v * (qs - e_mins) - c * qs
        best_int = int(qs[int(np.argmax(profs))])
        return {
            "valid": True,
            "Cu": float(cu_val),
            "Co": float(co_val),
            "CR": float(cr),
            "Q_star": float(q_star),
            "opt_profit": float(opt_profit),
            "best_int": best_int,
        }

    def solve_ss_dp(K: float, cu: float, h: float, b: float, lam: float) -> dict:
        """Vectorized 6-period backward DP matching examples/17-inventory/model.py."""
        d_vals = np.arange(DMAX + 1)
        pd = poisson.pmf(d_vals, lam)
        pd[-1] += 1.0 - pd.sum()

        n_x = len(X_GRID)
        diff = X_GRID[:, None] - d_vals[None, :]
        imm_cost = h * np.maximum(diff, 0) + b * np.maximum(-diff, 0)
        nxt_idx = np.clip(diff, LO, HI) - LO

        y_ge_x = np.triu(np.ones((n_x, n_x), dtype=bool))
        strict_up = np.triu(np.ones((n_x, n_x), dtype=bool), k=1)
        order_cost = K * strict_up.astype(float) + cu * np.maximum(X_GRID[None, :] - X_GRID[:, None], 0.0)

        V = np.zeros(n_x, dtype=float)
        policies = []
        for _ in range(DEF_T - 1, -1, -1):
            g_y = (imm_cost + V[nxt_idx]) @ pd
            cand = np.where(y_ge_x, order_cost + g_y[None, :], np.inf)
            best_j = np.argmin(cand, axis=1)
            V = cand[np.arange(n_x), best_j]
            policies.insert(0, X_GRID[best_j].copy())

        periods = []
        all_ss = True
        for t_idx, pol in enumerate(policies):
            ords = pol > X_GRID
            if ords.any():
                s_val = int(X_GRID[ords].max())
                targets = set(int(val) for val in pol[ords])
                is_ss = bool(ords[X_GRID <= s_val].all() and not ords[X_GRID > s_val].any() and len(targets) == 1)
                S_val = int(pol[int(np.where(X_GRID == s_val)[0][0])])
            else:
                s_val, S_val, is_ss = LO - 1, LO, True
            all_ss = all_ss and is_ss
            periods.append({"period": t_idx + 1, "label": f"T{t_idx + 1}", "s": s_val, "S": S_val, "gap": S_val - s_val})

        return {
            "cost_x0": float(V[0 - LO]),
            "V1": V,
            "periods": periods,
            "all_sS": all_ss,
        }

    def verify_baseline() -> None:
        """Confirm Part A and Part B match examples/17-inventory/output.txt."""
        a = solve_newsvendor(DEF_P, DEF_C, DEF_V, DEF_MU, DEF_SD)
        assert a["valid"]
        assert abs(a["CR"] - 2.0 / 3.0) < 1e-9
        assert abs(a["Q_star"] - 108.614546) < 1e-3
        assert abs(a["opt_profit"] - 534.552) < 1e-2
        assert a["best_int"] == 109

        b = solve_ss_dp(DEF_K, DEF_CU, DEF_H, DEF_B, DEF_LAM)
        assert abs(b["cost_x0"] - 144.667) < 1e-2
        assert (b["periods"][0]["s"], b["periods"][0]["S"]) == (2, 15)
        assert (b["periods"][3]["s"], b["periods"][3]["S"]) == (3, 13)
        assert (b["periods"][5]["s"], b["periods"][5]["S"]) == (-4, 5)
        assert b["all_sS"] is True

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 17. 재고와 안전재고: 단일 시즌 Newsvendor & 6기간 `(s, S)` 동적계획법",
            "intro": (
                "**Part A (단일 시즌)**에서는 판가 $p$, 원가 $c$, 잔존가 $v$와 수요 분포 $(\\mu, \\sigma)$를 조절해 임계비율과 최적 생산량 $Q^*$를 확인하고, "
                "**Part B (6기간 다기간)**에서는 고정 발주비 $K$, 보관비 $h$, 품절 벌금 $b$, 평균 수요 $\\lambda$를 바꿔 **`(s, S)` 주문대 구간**이 어떻게 변하는지 살펴보세요. *(가상 수치)*"
            ),
            "part_lbl": "모델 선택",
            "parts": {
                "Part A: 단일 시즌 Newsvendor (공식 해)": "part_a",
                "Part B: 6기간 (s, S) 동적계획법 (Bellman DP)": "part_b",
            },
            "dag_labels": {
                "Cu": "품절 손실 C_u = p - c",
                "Co": "과잉 손실 C_o = c - v",
                "CR": "임계비율 CR = C_u / (C_u + C_o)",
                "Qstar": "최적 생산량 Q*",
                "profit": "기대 이익 E[Π(Q*)]",
            },
            "param_labels": {
                "p": "판매가 p",
                "c": "단위 원가 c",
                "v": "잔존 가치 v",
                "mu": "평균 수요 μ",
                "sd": "표준편차 σ",
            },
            "notes_a": {
                "cr": "임계비율 P(D ≤ Q*) = C_u / (C_u + C_o) — 품절·과잉 단가가 균형을 이루는 분위수",
                "prof": "정규수요에서의 닫힌 식 기대 이익",
            },
            "notes_b": {
                "bell": "주문하면 고정비 K가 드므로 x ≤ s_t일 때만 S_t까지 한 번에 보충",
                "dem": "기간별 Poisson(λ) 수요 분포에 대한 기대 보관·품절 비용 + 차기 가치",
            },
            "eq_b_hint": "예: 고정 발주비 `K = 20 → 45`로 올리면 주문 횟수를 줄이기 위해 `(s, S)` 폭이 넓어집니다.",
            "pdf_title": "수요 분포 Normal(μ, σ²)와 서비스 수준 Q* (음영 = 미품절 확률 CR)",
            "prof_title": "주문량 Q에 따른 기대 이익 E[Π(Q)]",
            "ss_title": "기간별 최적 (s_t, S_t) 정책 구간 (s_t 이하이면 S_t까지 주문)",
            "vf_title": "초기 재고 x에 따른 6기간 최소 기대 총비용 V_1(x)",
            "ax_q": "주문량 Q",
            "ax_pdf": "밀도 f(D)",
            "ax_prof": "기대 이익",
            "ax_per": "기간",
            "ax_inv": "재고 위치 (x, s, S)",
            "ax_cost": "기대 총비용 V_1(x)",
            "readout_a": (
                "### Part A 결과 (`p={p:.1f}`, `c={c:.1f}`, `v={v:.1f}`, `μ={mu:.0f}`, `σ={sd:.0f}`)\n"
                "- **단위 마진 vs 재고 손실:** $C_u = {cu:.1f}$ vs $C_o = {co:.1f}$ → **임계비율 $\\mathrm{{CR}} = {cr:.4f}$** (`{pct:.1f}%` 서비스 수준)\n"
                "- **최적 생산량:** $Q^* = {qstar:.3f}$ (안전재고 `{ss:+.2f}`, 정수 최적 `{qint}`개) · **최대 기대 이익 `{prof:.2f}`**"
            ),
            "invalid_a": "### 마진 조건 확인 필요 (`p > c > v` 필요)\n\n현재 $C_u = p - c = {cu:.1f}$, $C_o = c - v = {co:.1f}$입니다. 의미 있는 뉴스벤더 균형을 위해 `p > c > v`가 되도록 조절해 주세요.",
            "readout_b": (
                "### Part B 결과 (`K={K:.0f}`, `h={h:.1f}`, `b={b:.1f}`, `λ={lam:.1f}`, `c_u=2.0`)\n"
                "- **초기 재고 `x_0 = 0`에서의 기대 총비용:** **`{cost:.3f}`**\n"
                "- **전 기간 `(s, S)` 구조 성립 여부:** `{is_ss}` · 1기 `(s={s1}, S={S1})` · 4기 `(s={s4}, S={S4})` · 6기 `(s={s6}, S={S6})`"
            ),
            "footer": "출처: `or-cards` [examples/17-inventory](https://github.com/ie-on-ai/or-cards/tree/main/examples/17-inventory) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 17. Inventory & Safety Stock: Single-Season Newsvendor & 6-Period `(s, S)` DP",
            "intro": (
                "Switch between **Part A (Single-Season Newsvendor)** — scrub selling price $p$, unit cost $c$, salvage $v$, and demand $(\\mu, \\sigma)$ in FormulaDAG — "
                "and **Part B (6-Period DP)** — scrub fixed order cost $K$, holding $h$, backlog $b$, and mean demand $\\lambda$ to watch the **`(s, S)` order band** expand and contract. *(Synthetic)*"
            ),
            "part_lbl": "Model part",
            "parts": {
                "Part A: Newsvendor (Closed-Form Critical Ratio)": "part_a",
                "Part B: 6-Period (s, S) Dynamic Programme": "part_b",
            },
            "dag_labels": {
                "Cu": "Underage C_u = p - c",
                "Co": "Overage C_o = c - v",
                "CR": "Critical ratio CR",
                "Qstar": "Optimal Q*",
                "profit": "Expected profit E[Π(Q*)]",
            },
            "param_labels": {
                "p": "Selling price p",
                "c": "Unit cost c",
                "v": "Salvage v",
                "mu": "Mean demand μ",
                "sd": "Std dev σ",
            },
            "notes_a": {
                "cr": "Optimal service level P(D ≤ Q*) = C_u / (C_u + C_o)",
                "prof": "Exact Normal-demand expected profit at Q*",
            },
            "notes_b": {
                "bell": "Fixed setup K makes it optimal to batch: order up to S_t only when x ≤ s_t",
                "dem": "Expectation over Poisson(λ) demand plus next-period value-to-go V_{t+1}",
            },
            "eq_b_hint": "Try raising fixed order cost `K = 20 → 45`: the order band `(s_t, S_t)` widens to order less often in larger batches.",
            "pdf_title": "Normal Demand Density & Optimal Q* (shaded area = CR)",
            "prof_title": "Expected Profit Curve E[Π(Q)] vs Order Quantity Q",
            "ss_title": "Optimal (s_t, S_t) Band by Period (order to S_t whenever x ≤ s_t)",
            "vf_title": "6-Period Minimum Expected Total Cost V_1(x) vs Start Inventory x",
            "ax_q": "Order quantity Q",
            "ax_pdf": "Density f(D)",
            "ax_prof": "Expected profit",
            "ax_per": "Period",
            "ax_inv": "Inventory position",
            "ax_cost": "Expected total cost V_1(x)",
            "readout_a": (
                "### Part A Readout (`p={p:.1f}`, `c={c:.1f}`, `v={v:.1f}`, `μ={mu:.0f}`, `σ={sd:.0f}`)\n"
                "- **Underage vs Overage:** $C_u = {cu:.1f}$ vs $C_o = {co:.1f}$ → **Critical Ratio $\\mathrm{{CR}} = {cr:.4f}$** (`{pct:.1f}%` service level)\n"
                "- **Optimal order:** $Q^* = {qstar:.3f}$ (safety stock `{ss:+.2f}`, best integer `{qint}`) · **Expected profit `{prof:.2f}`**"
            ),
            "invalid_a": "### Economic Margin Violated (`p > c > v` required)\n\nCurrently $C_u = {cu:.1f}$, $C_o = {co:.1f}$. Adjust sliders so `p > c > v`.",
            "readout_b": (
                "### Part B Readout (`K={K:.0f}`, `h={h:.1f}`, `b={b:.1f}`, `λ={lam:.1f}`, `c_u=2.0`)\n"
                "- **Minimum expected 6-period cost from `x_0 = 0`:** **`{cost:.3f}`**\n"
                "- **Exact `(s, S)` in all 6 periods:** `{is_ss}` · T1 `(s={s1}, S={S1})` · T4 `(s={s4}, S={S4})` · T6 `(s={s6}, S={S6})`"
            ),
            "footer": "Source: `or-cards` [examples/17-inventory](https://github.com/ie-on-ai/or-cards/tree/main/examples/17-inventory) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
        },
    }


@app.cell(hide_code=True)
def _():
    lang = mo.ui.radio(options={"한국어": "ko", "English": "en"}, value="한국어", inline=True)
    lang
    return (lang,)


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    _pkeys = list(_t["parts"].keys())
    part = mo.ui.radio(options=_t["parts"], value=_pkeys[0], label=_t["part_lbl"], inline=True)
    mo.vstack([mo.md(f"{_t['title']}\n\n{_t['intro']}"), part], gap=0.45)
    return (part,)


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    _theme = "dark" if mo.app_meta().theme == "dark" else "light"
    dag_a = mo.ui.anywidget(
        FormulaDAG(
            {
                "Cu": {
                    "tex": r"C_u = \tangle{p} - \tangle{c}",
                    "label": _t["dag_labels"]["Cu"],
                    "digits": 1,
                    "color": HANJI["pine"],
                    "fn": lambda p, c: p - c,
                },
                "Co": {
                    "tex": r"C_o = \tangle{c} - \tangle{v}",
                    "label": _t["dag_labels"]["Co"],
                    "digits": 1,
                    "color": HANJI["amber"],
                    "fn": lambda c, v: c - v,
                },
                "CR": {
                    "tex": r"\mathrm{CR} = \note{cr}{\frac{\use{Cu}}{\use{Cu} + \use{Co}}}",
                    "label": _t["dag_labels"]["CR"],
                    "digits": 4,
                    "row": 2,
                    "color": HANJI["plum"],
                    "fn": lambda Cu, Co: Cu / (Cu + Co) if (Cu > 0 and Co > 0) else 0.0,
                },
                "Qstar": {
                    "tex": r"Q^* = \tangle{mu} + \tangle{sd}\,\Phi^{-1}\bigl(\use{CR}\bigr)",
                    "label": _t["dag_labels"]["Qstar"],
                    "digits": 3,
                    "row": 3,
                    "color": HANJI["blue"],
                    "fn": lambda mu, sd, CR: max(0.0, float(mu + sd * norm.ppf(CR))) if 0.0 < CR < 1.0 else float(mu),
                },
                "profit": {
                    "tex": r"\Pi^* = \note{prof}{\mathbb{E}\bigl[\Pi(Q^*)\bigr]}",
                    "label": _t["dag_labels"]["profit"],
                    "digits": 2,
                    "row": 3,
                    "color": HANJI["pine"],
                    "fn": lambda Qstar, p, c, v, mu, sd: profit_normal(Qstar, p, c, v, mu, sd),
                },
            },
            parameters={
                "p": {"value": 10.0, "min_value": 4.5, "max_value": 24.0, "step": 0.5, "digits": 1, "display": "number", "symbol": "p", "label": _t["param_labels"]["p"], "color": HANJI["pine"]},
                "c": {"value": 4.0, "min_value": 1.5, "max_value": 14.0, "step": 0.5, "digits": 1, "display": "number", "symbol": "c", "label": _t["param_labels"]["c"], "color": HANJI["amber"]},
                "v": {"value": 1.0, "min_value": 0.0, "max_value": 8.0, "step": 0.5, "digits": 1, "display": "number", "symbol": "v", "label": _t["param_labels"]["v"], "color": HANJI["muted"]},
                "mu": {"value": 100.0, "min_value": 40.0, "max_value": 180.0, "step": 5.0, "digits": 0, "display": "number", "symbol": r"\mu", "label": _t["param_labels"]["mu"], "color": HANJI["blue"]},
                "sd": {"value": 20.0, "min_value": 5.0, "max_value": 45.0, "step": 1.0, "digits": 0, "display": "number", "symbol": r"\sigma", "label": _t["param_labels"]["sd"], "color": HANJI["plum"]},
            },
            notes={
                "cr": {"text": _t["notes_a"]["cr"], "side": "top", "color": HANJI["plum"]},
                "prof": {"text": _t["notes_a"]["prof"], "side": "bottom", "color": HANJI["pine"]},
            },
            theme=_theme,
        )
    )
    eq_b = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"V_t(x) &= \min_{y \ge x}\Bigl\{\note{bell}{\tangle{K}\,\mathbf{1}[y>x]} + 2(y-x) + G_t(y)\Bigr\} \\"
                r"G_t(y) &= \note{dem}{\sum_{d=0}^{25} \pi_d(\tangle{lam})\Bigl[\tangle{h}(y-d)^+ + \tangle{b}(d-y)^+ + V_{t+1}(y-d)\Bigr]}"
                r"\end{aligned}"
            ),
            parameters={
                "K": {"value": 20, "min_value": 0, "max_value": 60, "step": 5, "digits": 0, "color": HANJI["plum"]},
                "h": {"value": 1.0, "min_value": 0.5, "max_value": 5.0, "step": 0.5, "digits": 1, "color": HANJI["pine"]},
                "b": {"value": 5.0, "min_value": 1.0, "max_value": 15.0, "step": 0.5, "digits": 1, "color": HANJI["crimson"]},
                "lam": {"value": 5.0, "min_value": 2.0, "max_value": 10.0, "step": 0.5, "digits": 1, "color": HANJI["blue"]},
            },
            notes={
                "bell": {"text": _t["notes_b"]["bell"], "side": "top", "color": HANJI["plum"]},
                "dem": {"text": _t["notes_b"]["dem"], "side": "bottom", "color": HANJI["blue"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    return dag_a, eq_b


@app.cell(hide_code=True)
def _(dag_a, eq_b, lang, part):
    _t = COPY[lang.value]
    _is_dark = mo.app_meta().theme == "dark"

    if part.value == "part_a":
        _va = dag_a.values
        _p, _c, _v_val = float(_va["p"]), float(_va["c"]), float(_va["v"])
        _mu, _sd = float(_va["mu"]), float(_va["sd"])
        _sol_a = solve_newsvendor(_p, _c, _v_val, _mu, _sd)

        _q_lo = max(0.0, _mu - 3.5 * _sd)
        _q_hi = _mu + 3.5 * _sd
        _q_grid = np.linspace(_q_lo, _q_hi, 140)
        _pdf_rows = [{"q": float(q), "dens": float(norm.pdf(q, _mu, _sd))} for q in _q_grid]
        _fill_hi = _sol_a["Q_star"] if _sol_a["valid"] else _mu
        _fill_rows = [{"q": r["q"], "dens": r["dens"]} for r in _pdf_rows if r["q"] <= _fill_hi]

        _prof_rows = [{"q": float(q), "prof": profit_normal(float(q), _p, _c, _v_val, _mu, _sd)} for q in _q_grid]
        _opt_pt = [{"q": _sol_a["Q_star"], "prof": _sol_a["opt_profit"]}] if _sol_a["valid"] else []
        _mean_prof = profit_normal(_mu, _p, _c, _v_val, _mu, _sd)

        _pdf_plot = ObservablePlot(
            """
            const rootCls = document.documentElement.classList;
            const bodyCls = document.body.classList;
            const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
            const pick = (k) => palette[k][dark ? "dark" : "light"];
            return Plot.plot({
                width,
                height,
                marginLeft: 50,
                marginBottom: 42,
                marginTop: 22,
                marginRight: 18,
                x: { domain: xDom, grid: true, label: axQ },
                y: { grid: true, label: axPdf },
                marks: [
                    Plot.areaY(fillRows, { x: "q", y: "dens", fill: pick("blue"), fillOpacity: 0.22 }),
                    Plot.line(pdfRows, { x: "q", y: "dens", stroke: pick("ink"), strokeWidth: 2 }),
                    Plot.ruleX([muVal], { stroke: pick("muted"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                    Plot.ruleX([qStar], { stroke: pick("amber"), strokeWidth: 2.5 }),
                    Plot.ruleY([0]),
                ],
            })
            """,
            variables={
                "palette": HANJI,
                "isDark": _is_dark,
                "xDom": [float(_q_lo), float(_q_hi)],
                "axQ": _t["ax_q"],
                "axPdf": _t["ax_pdf"],
                "pdfRows": _pdf_rows,
                "fillRows": _fill_rows,
                "muVal": _mu,
                "qStar": _fill_hi,
            },
            width=450,
            height=300,
        )

        _prof_plot = ObservablePlot(
            """
            const rootCls = document.documentElement.classList;
            const bodyCls = document.body.classList;
            const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
            const pick = (k) => palette[k][dark ? "dark" : "light"];
            return Plot.plot({
                width,
                height,
                marginLeft: 54,
                marginBottom: 42,
                marginTop: 22,
                marginRight: 18,
                x: { domain: xDom, grid: true, label: axQ },
                y: { grid: true, label: axProf },
                marks: [
                    Plot.ruleX([muVal], { stroke: pick("muted"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                    Plot.line(profRows, { x: "q", y: "prof", stroke: pick("pine"), strokeWidth: 2.6 }),
                    Plot.dot([{ q: muVal, prof: meanProf }], { x: "q", y: "prof", r: 5, fill: pick("muted"), stroke: "white", strokeWidth: 1.2 }),
                    Plot.dot(optPt, { x: "q", y: "prof", r: 6.5, fill: pick("amber"), stroke: "white", strokeWidth: 1.5 }),
                ],
            })
            """,
            variables={
                "palette": HANJI,
                "isDark": _is_dark,
                "xDom": [float(_q_lo), float(_q_hi)],
                "axQ": _t["ax_q"],
                "axProf": _t["ax_prof"],
                "profRows": _prof_rows,
                "optPt": _opt_pt,
                "muVal": _mu,
                "meanProf": _mean_prof,
            },
            width=450,
            height=300,
        )

        _readout = (
            _t["readout_a"].format(
                p=_p, c=_c, v=_v_val, mu=_mu, sd=_sd,
                cu=_sol_a["Cu"], co=_sol_a["Co"], cr=_sol_a["CR"], pct=100.0 * _sol_a["CR"],
                qstar=_sol_a["Q_star"], ss=_sol_a["Q_star"] - _mu, qint=_sol_a["best_int"], prof=_sol_a["opt_profit"],
            )
            if _sol_a["valid"]
            else _t["invalid_a"].format(cu=_sol_a["Cu"], co=_sol_a["Co"])
        )
        _charts = mo.hstack(
            [
                mo.vstack([mo.md(f"**{_t['pdf_title']}**"), _pdf_plot], gap=0.25),
                mo.vstack([mo.md(f"**{_t['prof_title']}**"), _prof_plot], gap=0.25),
            ],
            align="start",
            gap=1.2,
        )
        _view = mo.vstack([dag_a, _charts, mo.md(_readout)], gap=0.75)
    else:
        _vb = eq_b.values
        _K, _h, _b, _lam = float(_vb["K"]), float(_vb["h"]), float(_vb["b"]), float(_vb["lam"])
        _sol_b = solve_ss_dp(_K, DEF_CU, _h, _b, _lam)
        _pers = _sol_b["periods"]
        _pts_s = [{"label": p["label"], "y": p["s"], "kind": "s_t", "ck": "amber"} for p in _pers]
        _pts_S = [{"label": p["label"], "y": p["S"], "kind": "S_t", "ck": "blue"} for p in _pers]

        _ss_plot = ObservablePlot(
            """
            const rootCls = document.documentElement.classList;
            const bodyCls = document.body.classList;
            const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
            const pick = (k) => palette[k][dark ? "dark" : "light"];
            return Plot.plot({
                width,
                height,
                marginLeft: 48,
                marginBottom: 42,
                marginTop: 22,
                marginRight: 18,
                x: { domain: labels, label: axPer },
                y: { grid: true, label: axInv },
                marks: [
                    Plot.ruleY([0], { stroke: pick("muted"), strokeDasharray: "3,3" }),
                    Plot.link(periods, { x1: "label", x2: "label", y1: "s", y2: "S", stroke: pick("pine"), strokeWidth: 5, strokeOpacity: 0.45 }),
                    Plot.line(ptsS, { x: "label", y: "y", stroke: pick("blue"), strokeWidth: 2 }),
                    Plot.line(ptss, { x: "label", y: "y", stroke: pick("amber"), strokeWidth: 2 }),
                    Plot.dot(ptsS, { x: "label", y: "y", r: 5.5, fill: pick("blue"), stroke: "white", strokeWidth: 1.2 }),
                    Plot.dot(ptss, { x: "label", y: "y", r: 5.5, fill: pick("amber"), stroke: "white", strokeWidth: 1.2 }),
                    Plot.text(ptsS, { x: "label", y: "y", text: (d) => "S=" + d.y, dy: -11, fill: pick("blue"), fontSize: 10.5, fontWeight: 600 }),
                    Plot.text(ptss, { x: "label", y: "y", text: (d) => "s=" + d.y, dy: 14, fill: pick("amber"), fontSize: 10.5, fontWeight: 600 }),
                ],
            })
            """,
            variables={
                "palette": HANJI,
                "isDark": _is_dark,
                "labels": [p["label"] for p in _pers],
                "axPer": _t["ax_per"],
                "axInv": _t["ax_inv"],
                "periods": _pers,
                "ptsS": _pts_S,
                "ptss": _pts_s,
            },
            width=450,
            height=300,
        )

        _vf_rows = [{"x": int(x), "v": float(val)} for x, val in zip(X_GRID, _sol_b["V1"]) if -20 <= x <= 30]
        _vf_plot = ObservablePlot(
            """
            const rootCls = document.documentElement.classList;
            const bodyCls = document.body.classList;
            const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
            const pick = (k) => palette[k][dark ? "dark" : "light"];
            return Plot.plot({
                width,
                height,
                marginLeft: 52,
                marginBottom: 42,
                marginTop: 22,
                marginRight: 18,
                x: { domain: [-20, 30], grid: true, label: axInv },
                y: { grid: true, label: axCost },
                marks: [
                    Plot.ruleX([s1], { stroke: pick("amber"), strokeDasharray: "4,3", strokeWidth: 1.8 }),
                    Plot.ruleX([0], { stroke: pick("muted"), strokeDasharray: "2,2" }),
                    Plot.line(vfRows, { x: "x", y: "v", stroke: pick("plum"), strokeWidth: 2.5 }),
                    Plot.dot([{ x: 0, v: cost0 }], { x: "x", y: "v", r: 6, fill: pick("blue"), stroke: "white", strokeWidth: 1.4 }),
                ],
            })
            """,
            variables={
                "palette": HANJI,
                "isDark": _is_dark,
                "axInv": _t["ax_inv"],
                "axCost": _t["ax_cost"],
                "vfRows": _vf_rows,
                "s1": _pers[0]["s"],
                "cost0": _sol_b["cost_x0"],
            },
            width=450,
            height=300,
        )

        _readout_b = _t["readout_b"].format(
            K=_K, h=_h, b=_b, lam=_lam,
            cost=_sol_b["cost_x0"],
            is_ss=str(_sol_b["all_sS"]),
            s1=_pers[0]["s"], S1=_pers[0]["S"],
            s4=_pers[3]["s"], S4=_pers[3]["S"],
            s6=_pers[5]["s"], S6=_pers[5]["S"],
        )
        _charts_b = mo.hstack(
            [
                mo.vstack([mo.md(f"**{_t['ss_title']}**"), _ss_plot], gap=0.25),
                mo.vstack([mo.md(f"**{_t['vf_title']}**"), _vf_plot], gap=0.25),
            ],
            align="start",
            gap=1.2,
        )
        _view = mo.vstack([mo.vstack([eq_b, mo.md(f"<small>{_t['eq_b_hint']}</small>")], gap=0.35), _charts_b, mo.md(_readout_b)], gap=0.75)

    _view
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
