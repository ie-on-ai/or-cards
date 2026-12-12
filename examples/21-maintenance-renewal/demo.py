# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 21 interactive WASM demo: Markov wear-out renewal-reward cost curve, FormulaDAG, and increasing hazard."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import numpy as np
    from wigglystuff import FormulaDAG, ObservablePlot

    BASE_P = np.array(
        [
            [0.80, 0.15, 0.00, 0.00, 0.05],
            [0.00, 0.70, 0.20, 0.00, 0.10],
            [0.00, 0.00, 0.65, 0.25, 0.10],
            [0.00, 0.00, 0.00, 0.60, 0.40],
            [0.00, 0.00, 0.00, 0.00, 1.00],
        ],
        dtype=float,
    )
    DEF_CF = 100.0
    DEF_CP = 20.0
    DEF_N = 8
    DEF_P4F = 0.40
    N_MAX = 30

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "crimson": {"light": "#B52B2B", "dark": "#F27979"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def build_P(p4f: float) -> np.ndarray:
        """Return 5x5 Markov wear matrix with adjustable state-4 -> F failure jump p4f."""
        p = BASE_P.copy()
        p[3, 4] = float(p4f)
        p[3, 3] = 1.0 - float(p4f)
        return p

    def expected_life_state1(p4f: float) -> np.ndarray:
        """Expected weeks to failure (I - Q)^{-1} 1 for working states 1..4."""
        q = build_P(p4f)[:4, :4]
        return np.linalg.solve(np.eye(4) - q, np.ones(4))

    def survival_table(p4f: float, k_max: int = 40) -> np.ndarray:
        """Return alive[k] = P(L > k) for k = 0..k_max."""
        p = build_P(p4f)
        d = np.zeros(5, dtype=float)
        d[0] = 1.0
        alive = []
        for _ in range(k_max + 1):
            alive.append(float(d[:4].sum()))
            d = d @ p
        return np.array(alive, dtype=float)

    def renewal_metrics(cf: float, cp: float, n: int, p4f: float) -> tuple[float, float, float, float, float]:
        """Compute (E[L], alive_n, E[min(L, n)], g(n), g_rtf)."""
        t = expected_life_state1(p4f)
        alive = survival_table(p4f, max(n, N_MAX))
        a_n = float(alive[n])
        e_len = float(alive[:n].sum())
        e_cost = float(cp * a_n + cf * (1.0 - a_n))
        return float(t[0]), a_n, e_len, float(e_cost / e_len), float(cf / t[0])

    def solve_renewal(cf: float, cp: float, n_cur: int, p4f: float) -> dict:
        """Evaluate renewal-reward rates for n=1..40 plus survival and discrete hazard curves."""
        t = expected_life_state1(p4f)
        alive = survival_table(p4f, 40)
        rates = {}
        for n in range(1, 41):
            a_n = alive[n]
            rates[n] = float((cp * a_n + cf * (1.0 - a_n)) / alive[:n].sum())
        n_best = min(rates, key=rates.get)
        rtf_rate = float(cf / t[0])

        hazard = []
        for k in range(1, 26):
            p_k = max(0.0, float(alive[k - 1] - alive[k]))
            h_k = p_k / alive[k - 1] if alive[k - 1] > 1e-12 else 0.0
            hazard.append({"k": k, "surv": float(alive[k]), "hazard": float(h_k)})

        return {
            "t": t,
            "alive": alive,
            "rates": rates,
            "n_best": int(n_best),
            "best_rate": float(rates[n_best]),
            "cur_rate": float(rates[n_cur]),
            "rtf_rate": rtf_rate,
            "hazard": hazard,
        }

    def verify_baseline() -> None:
        """Confirm baseline values match examples/21-maintenance-renewal/output.txt."""
        res = solve_renewal(DEF_CF, DEF_CP, DEF_N, DEF_P4F)
        assert np.allclose(res["t"], [9.8214, 6.4286, 4.6429, 2.5], atol=1e-4)
        assert abs(res["rtf_rate"] - 10.1818) < 1e-3
        assert res["n_best"] == 8
        assert abs(res["rates"][4] - 10.2735) < 1e-3
        assert abs(res["rates"][8] - 9.1695) < 1e-3
        assert abs(res["rates"][12] - 9.4775) < 1e-3

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 21. 설비 보전과 예방 교체 주기: 마르코프 열화 사슬과 갱신-보상 비용",
            "intro": (
                "**사후 교체비 $C_f$**, **예방 교체비 $C_p$**, **계획 교체 주기 $n$주**, **불량 상태(4) 고장 확률 $p_{4F}$**를 드래그해 보세요. "
                "설비가 낡을수록 주간 위험률(hazard)이 증가하기 때문에, 고장 전 예방 교체가 **고장 후 교체(RTF)**보다 장기 주당 비용을 낮춥니다. *(가상 수치)*"
            ),
            "dag_labels": {
                "e_life": "기대 수명 E[L] (주)",
                "surv_n": "n주 생존확률 a_n",
                "e_len": "평균 주기 길이 E[min(L,n)]",
                "g_pm": "예방 교체 주당 비용 ρ(n)",
                "g_rtf": "고장 후 교체 비용 ρ_RTF",
            },
            "param_labels": {
                "Cf": "고장 교체비 C_f",
                "Cp": "예방 교체비 C_p",
                "n": "교체 주기 n (주)",
                "p4f": "불량상태 고장확률 p_{4F}",
            },
            "notes": {
                "pm": "예방 교체 ρ(n): 조기 교체는 너무 자주 바꾸고, 너무 늦추면 고장 비율 (1 - a_n)이 급증",
                "rtf": "고장 후 교체 ρ_RTF = C_f / E[L]: 예방 교체 최적 주기 n*가 이 점선 아래에 있으면 예방 보전이 유리",
            },
            "rate_title": "교체 주기 n에 따른 주당 장기 비용 ρ(n) vs 고장 후 교체 (점선)",
            "haz_title": "주별 생존확률 a_k (파랑) vs 고장 위험률 h_k (주황)",
            "ax_n": "교체 주기 n (주)",
            "ax_rate": "주당 비용",
            "ax_k": "경과 주차 k",
            "ax_prob": "확률",
            "readout": (
                "### 현재 비교 (`C_f={Cf:.0f}`, `C_p={Cp:.0f}`, `n={n}`주, `p_{{4F}}={p4f:.2f}`)\n"
                "- **상태별 기대 잔여수명 `(1..4)`:** `[{t1:.4f}, {t2:.4f}, {t3:.4f}, {t4:.4f}]` 주\n"
                "- **고장 후 교체(RTF):** `{rtf:.4f}` /주 · **선택 주기 `n={n}`:** `{cur:.4f}` /주 (생존 `a_n = {an:.3f}`)\n"
                "- **최적 주기:** **`{best_msg}`**"
            ),
            "best_pm": "n* = {nb}주 (`{br:.4f}` /주 — RTF 대비 {save:.1f}% 절감)",
            "best_rtf": "예방 교체가 RTF보다 비쌈 (최적 finite n={nb}주는 `{br:.4f}` /주 — `C_p`를 낮추거나 마모가 심할수록 예방 보전이 유리)",
            "footer": "출처: `or-cards` [examples/21-maintenance-renewal](https://github.com/ie-on-ai/or-cards/tree/main/examples/21-maintenance-renewal) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 21. Preventive Maintenance & Renewal: Markov Wear Chain & Cost Rate",
            "intro": (
                "Drag **failure cost $C_f$**, **planned PM cost $C_p$**, **replacement age $n$ weeks**, and **bad-state fail jump $p_{4F}$** inside FormulaDAG. "
                "Because the discrete hazard rate rises with age as tools drift toward state 4, planned age replacement beats run-to-failure when failures carry an urgent penalty. *(Synthetic)*"
            ),
            "dag_labels": {
                "e_life": "Expected life E[L] (wks)",
                "surv_n": "Survival P(L > n)",
                "e_len": "Expected cycle E[min(L,n)]",
                "g_pm": "Age-n rate ρ(n) (/wk)",
                "g_rtf": "Run-to-failure ρ_RTF (/wk)",
            },
            "param_labels": {
                "Cf": "Failure cost C_f",
                "Cp": "Planned cost C_p",
                "n": "Replace age n (wks)",
                "p4f": "State-4 fail prob p_{4F}",
            },
            "notes": {
                "pm": "Too short wastes life; too long absorbs failure cost C_f with probability 1 - a_n",
                "rtf": "Run-to-failure baseline C_f / E[L] — finite PM beats RTF whenever the U-curve dips below this dashed line",
            },
            "rate_title": "Long-Run Cost per Week ρ(n) vs Run-to-Failure Baseline",
            "haz_title": "Survival Probability a_k (Blue) vs Increasing Failure Hazard h_k (Amber)",
            "ax_n": "Replacement interval n (weeks)",
            "ax_rate": "Cost per week",
            "ax_k": "Age k (weeks)",
            "ax_prob": "Probability",
            "readout": (
                "### Live Renewal Readout (`C_f={Cf:.0f}`, `C_p={Cp:.0f}`, `n={n}` wks, `p_{{4F}}={p4f:.2f}`)\n"
                "- **Expected weeks to failure `(states 1..4)`:** `[{t1:.4f}, {t2:.4f}, {t3:.4f}, {t4:.4f}]`\n"
                "- **Run-to-failure:** `{rtf:.4f}` /wk · **Selected `n={n}`:** `{cur:.4f}` /wk (survival `a_n = {an:.3f}`)\n"
                "- **Best policy:** **`{best_msg}`**"
            ),
            "best_pm": "n* = {nb} weeks ({br:.4f} /wk — {save:.1f}% below run-to-failure)",
            "best_rtf": "Run-to-failure wins (best finite n={nb} is {br:.4f} /wk — lower C_p or steeper wear makes PM pay)",
            "footer": "Source: `or-cards` [examples/21-maintenance-renewal](https://github.com/ie-on-ai/or-cards/tree/main/examples/21-maintenance-renewal) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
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
    mo.md(f"{_t['title']}\n\n{_t['intro']}")
    return


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    _theme = "dark" if mo.app_meta().theme == "dark" else "light"
    dag = mo.ui.anywidget(
        FormulaDAG(
            {
                "e_life": {
                    "tex": r"t_1 = \mathbb{E}[L] = \bigl[(I - Q(\tangle{p4f}))^{-1}\mathbf{1}\bigr]_1",
                    "label": _t["dag_labels"]["e_life"],
                    "digits": 4,
                    "color": HANJI["blue"],
                    "fn": lambda p4f: float(expected_life_state1(p4f)[0]),
                },
                "surv_n": {
                    "tex": r"a_n = \mathbb{P}(L > \tangle{n})",
                    "label": _t["dag_labels"]["surv_n"],
                    "digits": 4,
                    "color": HANJI["pine"],
                    "fn": lambda n, p4f: float(survival_table(p4f, int(round(n)))[int(round(n))]),
                },
                "e_len": {
                    "tex": r"\mathbb{E}[\min(L,\tangle{n})] = \sum_{k=0}^{\tangle{n}-1} a_k",
                    "label": _t["dag_labels"]["e_len"],
                    "digits": 4,
                    "row": 2,
                    "color": HANJI["blue"],
                    "fn": lambda n, p4f: float(survival_table(p4f, int(round(n)))[: int(round(n))].sum()),
                },
                "g_pm": {
                    "tex": r"\rho(n) = \note{pm}{\frac{\tangle{Cp}\use{surv_n} + \tangle{Cf}(1-\use{surv_n})}{\use{e_len}}}",
                    "label": _t["dag_labels"]["g_pm"],
                    "digits": 4,
                    "row": 3,
                    "color": HANJI["amber"],
                    "fn": lambda Cf, Cp, surv_n, e_len: float((Cp * surv_n + Cf * (1.0 - surv_n)) / e_len),
                },
                "g_rtf": {
                    "tex": r"\rho_{\mathrm{RTF}} = \note{rtf}{\frac{\tangle{Cf}}{\use{e_life}}}",
                    "label": _t["dag_labels"]["g_rtf"],
                    "digits": 4,
                    "row": 3,
                    "color": HANJI["plum"],
                    "fn": lambda Cf, e_life: float(Cf / e_life),
                },
            },
            parameters={
                "Cf": {"value": 100.0, "min_value": 40.0, "max_value": 300.0, "step": 5.0, "digits": 0, "display": "number", "symbol": "C_f", "label": _t["param_labels"]["Cf"], "color": HANJI["crimson"]},
                "Cp": {"value": 20.0, "min_value": 5.0, "max_value": 100.0, "step": 5.0, "digits": 0, "display": "number", "symbol": "C_p", "label": _t["param_labels"]["Cp"], "color": HANJI["pine"]},
                "n": {"value": 8, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "display": "number", "symbol": "n", "label": _t["param_labels"]["n"], "color": HANJI["amber"]},
                "p4f": {"value": 0.40, "min_value": 0.10, "max_value": 0.80, "step": 0.05, "digits": 2, "display": "number", "symbol": "p_{4F}", "label": _t["param_labels"]["p4f"], "color": HANJI["plum"]},
            },
            notes={
                "pm": {"text": _t["notes"]["pm"], "side": "bottom", "color": HANJI["amber"]},
                "rtf": {"text": _t["notes"]["rtf"], "side": "bottom", "color": HANJI["plum"]},
            },
            theme=_theme,
        )
    )
    dag
    return (dag,)


@app.cell(hide_code=True)
def _(dag, lang):
    _t = COPY[lang.value]
    _v = dag.values
    _Cf, _Cp = float(_v["Cf"]), float(_v["Cp"])
    _n_cur = int(round(_v["n"]))
    _p4f = float(_v["p4f"])

    _res = solve_renewal(_Cf, _Cp, _n_cur, _p4f)
    _curve = [{"n": int(k), "rate": float(_res["rates"][k])} for k in range(1, N_MAX + 1)]
    _nb = _res["n_best"]
    _opt_pt = [{"n": _nb, "rate": _res["best_rate"]}] if _nb <= N_MAX else []
    _cur_pt = [{"n": _n_cur, "rate": _res["cur_rate"]}]
    _y_vals = [r["rate"] for r in _curve] + [_res["rtf_rate"]]
    _y_dom = [max(0.0, min(_y_vals) * 0.88), max(_y_vals) * 1.06]
    _is_dark = mo.app_meta().theme == "dark"

    _rate_plot = ObservablePlot(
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
            x: { domain: [1, 30], grid: true, label: axN },
            y: { domain: yDom, grid: true, label: axRate },
            marks: [
                Plot.ruleY([rtfRate], { stroke: pick("plum"), strokeDasharray: "6,4", strokeWidth: 2 }),
                Plot.line(curve, { x: "n", y: "rate", stroke: pick("blue"), strokeWidth: 2.5 }),
                Plot.dot(optPt, { x: "n", y: "rate", r: 6.5, fill: pick("blue"), stroke: "white", strokeWidth: 1.5 }),
                Plot.dot(curPt, { x: "n", y: "rate", r: 6.5, fill: pick("amber"), stroke: "white", strokeWidth: 1.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axN": _t["ax_n"],
            "axRate": _t["ax_rate"],
            "yDom": [float(_y_dom[0]), float(_y_dom[1])],
            "rtfRate": float(_res["rtf_rate"]),
            "curve": _curve,
            "optPt": _opt_pt,
            "curPt": _cur_pt,
        },
        width=460,
        height=310,
    )

    _haz_plot = ObservablePlot(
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
            x: { domain: [1, 25], grid: true, label: axK },
            y: { domain: [0, 1], grid: true, label: axProb },
            marks: [
                Plot.ruleX([nCur], { stroke: pick("amber"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                Plot.line(hazRows, { x: "k", y: "surv", stroke: pick("blue"), strokeWidth: 2.4 }),
                Plot.line(hazRows, { x: "k", y: "hazard", stroke: pick("amber"), strokeWidth: 2.4 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axK": _t["ax_k"],
            "axProb": _t["ax_prob"],
            "nCur": min(_n_cur, 25),
            "hazRows": _res["hazard"],
        },
        width=440,
        height=310,
    )

    _save = 100.0 * (1.0 - _res["best_rate"] / _res["rtf_rate"]) if _res["rtf_rate"] > 0 else 0.0
    _best_msg = (
        _t["best_pm"].format(nb=_nb, br=_res["best_rate"], save=_save)
        if _res["best_rate"] < _res["rtf_rate"]
        else _t["best_rtf"].format(nb=_nb, br=_res["best_rate"])
    )
    _readout_md = _t["readout"].format(
        Cf=_Cf,
        Cp=_Cp,
        n=_n_cur,
        p4f=_p4f,
        t1=_res["t"][0],
        t2=_res["t"][1],
        t3=_res["t"][2],
        t4=_res["t"][3],
        rtf=_res["rtf_rate"],
        cur=_res["cur_rate"],
        an=float(_res["alive"][_n_cur]),
        best_msg=_best_msg,
    )

    _charts = mo.hstack(
        [
            mo.vstack([mo.md(f"**{_t['rate_title']}**"), _rate_plot], gap=0.25),
            mo.vstack([mo.md(f"**{_t['haz_title']}**"), _haz_plot], gap=0.25),
        ],
        align="start",
        gap=1.2,
    )
    mo.vstack([_charts, mo.md(_readout_md)], gap=0.75)
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
