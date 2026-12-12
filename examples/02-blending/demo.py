# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 2 interactive WASM demo: blending LP, property-space triangle, spec shadow prices, and infeasibility."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import numpy as np
    from scipy.optimize import linprog
    from wigglystuff import ObservablePlot, TangleLatex

    TOTAL = 100.0
    DEFAULT_COST = np.array([2.0, 5.0, 4.0], dtype=float)
    CONTENT = np.array([0.20, 0.60, 0.40], dtype=float)
    IMPURITY = np.array([0.05, 0.01, 0.04], dtype=float)
    DEFAULT_MIN_C = 40.0
    DEFAULT_MAX_Q = 2.5
    TOL = 1e-6

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def solve_blend(cost: np.ndarray, min_c: float, max_q: float) -> dict:
        """Solve min cost . x s.t. sum(x)=100, content.x>=min_c, impurity.x<=max_q, x>=0."""
        res = linprog(
            np.asarray(cost, dtype=float),
            A_ub=np.vstack([-CONTENT, IMPURITY]),
            b_ub=np.array([-float(min_c), float(max_q)], dtype=float),
            A_eq=np.array([[1.0, 1.0, 1.0]]),
            b_eq=np.array([TOTAL], dtype=float),
            bounds=[(0.0, None)] * 3,
            method="highs",
        )
        if res.status != 0:
            return {"feasible": False, "status": int(res.status), "message": res.message}
        x = np.where(np.abs(res.x) < 1e-12, 0.0, res.x)
        m0 = float(-res.ineqlin.marginals[0])
        m1 = float(-res.ineqlin.marginals[1])
        return {
            "feasible": True,
            "x": x,
            "obj": float(res.fun),
            "content": float(CONTENT @ x),
            "impurity": float(IMPURITY @ x),
            "price_content": 0.0 if abs(m0) < 1e-12 else m0,
            "price_impurity": 0.0 if abs(m1) < 1e-12 else m1,
        }

    def sweep_impurity_cost(cost: np.ndarray, min_c: float, max_q_cur: float) -> list[dict]:
        """Evaluate min blend cost across impurity caps q in [1.0, 5.5] keeping only feasible points."""
        pts = sorted({round(float(v), 4) for v in list(np.linspace(1.0, 5.5, 46)) + [1.0, 2.5, 3.0, 3.5, 5.0, max_q_cur]})
        rows: list[dict] = []
        for q in pts:
            sol = solve_blend(cost, min_c, q)
            if sol["feasible"]:
                rows.append({"q": float(q), "cost": float(sol["obj"])})
        return rows

    def verify_baseline() -> None:
        """Guard that default parameters match Card 2 output.txt."""
        sol = solve_blend(DEFAULT_COST, DEFAULT_MIN_C, DEFAULT_MAX_Q)
        assert sol["feasible"]
        assert np.allclose(sol["x"], [37.5, 62.5, 0.0], atol=TOL)
        assert abs(sol["obj"] - 387.5) < TOL
        assert abs(sol["content"] - 45.0) < TOL
        assert abs(sol["impurity"] - 2.5) < TOL
        assert abs(sol["price_content"]) < TOL
        assert abs(sol["price_impurity"] - 75.0) < TOL

        sol_step = solve_blend(DEFAULT_COST, DEFAULT_MIN_C, DEFAULT_MAX_Q + 0.1)
        assert sol_step["feasible"] and abs((sol["obj"] - sol_step["obj"]) - 7.5) < TOL

        sol_kink = solve_blend(DEFAULT_COST, DEFAULT_MIN_C, 3.5)
        assert sol_kink["feasible"]
        assert np.allclose(sol_kink["x"], [50.0, 50.0, 0.0], atol=TOL)
        assert abs(sol_kink["obj"] - 350.0) < TOL

        sol_inf = solve_blend(DEFAULT_COST, DEFAULT_MIN_C, 0.8)
        assert not sol_inf["feasible"]

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 2. 원료 배합 비율(LP): 스펙 조이기와 실행불가 경계",
            "intro": (
                "수식의 **단가**와 **규격 한계(유효 함량 $a_{\\min}$, 불순물 상한 $q_{\\max}$)**를 드래그해 보세요. "
                "가중 평균 제약 아래 최적 배합이 원료 A·B·C 삼각형의 어느 꼭짓점이나 변에 붙는지, 규격을 과하게 조이면 언제 **실행불가(infeasible)**가 되는지 바로 보입니다. *(가상 수치)*"
            ),
            "eq_hint": "예: 불순물 상한 `2.5`를 `1.0` 아래로 낮추거나(실행불가), `3.5`로 풀어 비용 절감 한계를 확인해 보세요.",
            "notes": {
                "cost": "원료 kg당 단가 (최소화 목표)",
                "spec": "불순물 상한 $q_{\\max}$ (kg) — 1 kg 완화당 비용 절감이 shadow price",
            },
            "tags": ["총량 (kg)", "유효 함량 (kg)", "불순물 상한"],
            "map_title": "물성 공간: 원료 A·B·C 삼각형과 규격 영역",
            "sweep_title": "불순물 상한 $q_{\\max}$ 변화에 따른 최소 비용",
            "ax_q": "불순물 (% / 100 kg)",
            "ax_c": "유효 함량 (% / 100 kg)",
            "ax_cost": "총 원가",
            "infeasible_title": "### 실행불가 (Infeasible): 규격을 만족하는 배합이 없습니다",
            "infeasible_body": (
                "원료 A·B·C의 유효 함량은 **20%~60%**, 불순물은 **1%~5%** 사이에 있으므로, "
                "어떤 비율로 섞어도 현재 규격($a_{{\\min}}={min_c:.0f}$, $q_{{\\max}}={max_q:.1f}$)을 동시에 채울 수 없습니다."
            ),
            "feasible_hdr": "### 최적 배합: `A = {a:.1f} kg, B = {b:.1f} kg, C = {c:.1f} kg`",
            "cost_line": "**총 원가:** `{obj:.2f}`{delta}",
            "delta": "직전 대비",
            "tbl_hdr": "| 항목 | 달성값 | 규격 한계 | Shadow price | 비고 |",
            "row_con": "유효 함량",
            "row_imp": "불순물",
            "bind": "규격에 걸림 (활성)",
            "slack": "여유 있음",
            "sp_con": "{v:.2f} (함량 +1 kg당 추가 비용)",
            "sp_imp": "{v:.2f} (불순물 +1 kg 허용당 절감)",
            "footer": "출처: `or-cards` [examples/02-blending](https://github.com/ie-on-ai/or-cards/tree/main/examples/02-blending) (`model.py`, `VERIFY.md`) · 합성 데이터 · SciPy HiGHS(WASM) 실행.",
        },
        "en": {
            "title": "# Card 2. Blending & Recipe Ratios (LP): Tightening Specs to Infeasibility",
            "intro": (
                "Drag **unit costs** or **spec limits ($a_{\\min}$ active content, $q_{\\max}$ impurity)** inside the LP. "
                "Watch the mix slide across the A-B-C material triangle — and turn **infeasible** when the spec box leaves the triangle. *(Synthetic numbers)*"
            ),
            "eq_hint": "Try scrubbing impurity cap `2.5` below `1.0` (infeasible) or up to `3.5` (basis shift at cost `350`).",
            "notes": {
                "cost": "Unit cost per kg of A, B, C (minimized)",
                "spec": "Impurity ceiling $q_{\\max}$ (kg) — cost saved per +1 kg allowed is its shadow price",
            },
            "tags": ["total kg", "content spec", "impurity cap"],
            "map_title": "Property Space: Material Triangle A–B–C vs Spec Box",
            "sweep_title": "Minimum Cost vs Impurity Ceiling $q_{\\max}$",
            "ax_q": "Impurity (% / 100 kg)",
            "ax_c": "Active content (% / 100 kg)",
            "ax_cost": "Total cost",
            "infeasible_title": "### Infeasible: No blend of A, B, C satisfies both specs",
            "infeasible_body": (
                "Raw materials span **20%–60%** active content and **1%–5%** impurity, so no non-negative mix totaling 100 kg "
                "can satisfy $a_{{\\min}}={min_c:.0f}$ and $q_{{\\max}}={max_q:.1f}$ simultaneously."
            ),
            "feasible_hdr": "### Cheapest Recipe: `A = {a:.1f} kg, B = {b:.1f} kg, C = {c:.1f} kg`",
            "cost_line": "**Total cost:** `{obj:.2f}`{delta}",
            "delta": "Δ vs prior",
            "tbl_hdr": "| Spec | Achieved | Limit | Shadow price | Status |",
            "row_con": "Active content",
            "row_imp": "Impurity",
            "bind": "Binding",
            "slack": "Slack",
            "sp_con": "{v:.2f} (extra cost per +1 kg content)",
            "sp_imp": "{v:.2f} (cost saved per +1 kg impurity)",
            "footer": "Source: `or-cards` [examples/02-blending](https://github.com/ie-on-ai/or-cards/tree/main/examples/02-blending) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser via SciPy HiGHS (WASM).",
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
    _gt = _t["tags"]
    lp_widget = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"\min_{x \ge 0}\quad & \note{cost}{\tangle{cA}\, x_A + \tangle{cB}\, x_B + \tangle{cC}\, x_C} \\"
                rf"\text{{s.t.}}\quad & x_A + x_B + x_C = 100 && \text{{({_gt[0]})}} \\"
                rf"& 0.20\, x_A + 0.60\, x_B + 0.40\, x_C \ge \tangle{{minC}} && \text{{({_gt[1]})}} \\"
                rf"& 0.05\, x_A + 0.01\, x_B + 0.04\, x_C \le \note{{spec}}{{\tangle{{maxQ}}}} && \text{{({_gt[2]})}}"
                r"\end{aligned}"
            ),
            parameters={
                "cA": {"value": 2.0, "min_value": 0.5, "max_value": 10.0, "step": 0.5, "digits": 1, "color": HANJI["plum"]},
                "cB": {"value": 5.0, "min_value": 0.5, "max_value": 10.0, "step": 0.5, "digits": 1, "color": HANJI["plum"]},
                "cC": {"value": 4.0, "min_value": 0.5, "max_value": 10.0, "step": 0.5, "digits": 1, "color": HANJI["plum"]},
                "minC": {"value": 40.0, "min_value": 10.0, "max_value": 65.0, "step": 1.0, "digits": 0, "color": HANJI["blue"]},
                "maxQ": {"value": 2.5, "min_value": 0.5, "max_value": 5.5, "step": 0.1, "digits": 1, "color": HANJI["amber"]},
            },
            notes={
                "cost": {"text": _t["notes"]["cost"], "side": "top", "color": HANJI["plum"]},
                "spec": {"text": _t["notes"]["spec"], "side": "bottom", "color": HANJI["amber"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    mo.vstack([lp_widget, mo.md(f"<small>{_t['eq_hint']}</small>")], gap=0.35)
    return (lp_widget,)


@app.cell(hide_code=True)
def _(lang, lp_widget):
    _t = COPY[lang.value]
    _v = lp_widget.values
    _c = lp_widget.committed_values
    _cost = np.array([_v["cA"], _v["cB"], _v["cC"]], dtype=float)
    _cost0 = np.array([_c["cA"], _c["cB"], _c["cC"]], dtype=float)
    _sol = solve_blend(_cost, _v["minC"], _v["maxQ"])
    _sol0 = solve_blend(_cost0, _c["minC"], _c["maxQ"])
    _changed = any(abs(_v[k] - _c[k]) > 1e-9 for k in _v)

    _tri = [
        {"q": 5.0, "c": 20.0, "label": "A (5%, 20%)"},
        {"q": 1.0, "c": 60.0, "label": "B (1%, 60%)"},
        {"q": 4.0, "c": 40.0, "label": "C (4%, 40%)"},
    ]
    _tri_closed = _tri + [_tri[0]]
    _spec_box = [{"x1": 0.0, "x2": float(_v["maxQ"]), "y1": float(_v["minC"]), "y2": 68.0}]
    _opt_pt = [{"q": _sol["impurity"], "c": _sol["content"], "label": "Opt"}] if _sol["feasible"] else []
    _ghost_pt = (
        [{"q": _sol0["impurity"], "c": _sol0["content"]}]
        if _changed and _sol0["feasible"]
        else []
    )
    _is_dark = mo.app_meta().theme == "dark"

    _map_plot = ObservablePlot(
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
            marginRight: 22,
            x: { domain: [0, 6.0], grid: true, label: axQ },
            y: { domain: [12, 68], grid: true, label: axC },
            marks: [
                Plot.rect(specBox, { x1: "x1", x2: "x2", y1: "y1", y2: "y2", fill: pick("blue"), fillOpacity: 0.08, clip: true }),
                Plot.line(triClosed, { x: "q", y: "c", fill: pick("pine"), fillOpacity: 0.16, stroke: pick("pine"), strokeWidth: 2 }),
                Plot.ruleX([maxQ], { stroke: pick("amber"), strokeWidth: 2, strokeDasharray: "5,3" }),
                Plot.ruleY([minC], { stroke: pick("blue"), strokeWidth: 2, strokeDasharray: "5,3" }),
                Plot.dot(tri, { x: "q", y: "c", r: 4.5, fill: pick("ink") }),
                Plot.text(tri, { x: "q", y: "c", text: "label", dy: -11, fill: pick("ink"), fontSize: 11, fontWeight: 600 }),
                Plot.dot(ghostPt, { x: "q", y: "c", r: 5.5, stroke: pick("muted"), fill: "none", strokeWidth: 1.8 }),
                Plot.dot(optPt, { x: "q", y: "c", r: 6.5, fill: pick("plum"), stroke: "white", strokeWidth: 1.5 }),
                Plot.text(optPt, { x: "q", y: "c", text: "label", dy: 14, fill: pick("plum"), fontWeight: 700, fontSize: 11.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axQ": _t["ax_q"],
            "axC": _t["ax_c"],
            "tri": _tri,
            "triClosed": _tri_closed,
            "specBox": _spec_box,
            "maxQ": float(_v["maxQ"]),
            "minC": float(_v["minC"]),
            "optPt": _opt_pt,
            "ghostPt": _ghost_pt,
        },
        width=460,
        height=330,
    )

    _sweep = sweep_impurity_cost(_cost, _v["minC"], _v["maxQ"])
    _c_vals = [r["cost"] for r in _sweep]
    _c_dom = [max(0.0, min(_c_vals) - 40.0), max(_c_vals) + 40.0] if _c_vals else [100.0, 600.0]
    _tangent = []
    _sweep_opt = []
    _sweep_ghost = []
    if _sol["feasible"]:
        _q0, _z0, _s0 = _v["maxQ"], _sol["obj"], -_sol["price_impurity"]
        _tangent = [{"q": 0.5, "cost": _z0 + _s0 * (0.5 - _q0)}, {"q": 5.5, "cost": _z0 + _s0 * (5.5 - _q0)}]
        _sweep_opt = [{"q": float(_v["maxQ"]), "cost": _sol["obj"]}]
    if _changed and _sol0["feasible"]:
        _sweep_ghost = [{"q": float(_c["maxQ"]), "cost": _sol0["obj"]}]

    _sweep_plot = ObservablePlot(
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
            marginRight: 20,
            x: { domain: [0.5, 5.5], grid: true, label: axQ },
            y: { domain: cDom, grid: true, label: axCost },
            marks: [
                Plot.ruleX([maxQ], { stroke: pick("amber"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                Plot.line(tangent, { x: "q", y: "cost", stroke: pick("plum"), strokeDasharray: "6,4", strokeWidth: 2, clip: true }),
                Plot.line(sweep, { x: "q", y: "cost", stroke: pick("pine"), strokeWidth: 2.6 }),
                Plot.dot(sweepGhost, { x: "q", y: "cost", r: 5.5, stroke: pick("muted"), fill: "none", strokeWidth: 1.8 }),
                Plot.dot(sweepOpt, { x: "q", y: "cost", r: 6.5, fill: pick("plum"), stroke: "white", strokeWidth: 1.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axQ": _t["ax_q"],
            "axCost": _t["ax_cost"],
            "cDom": [float(_c_dom[0]), float(_c_dom[1])],
            "maxQ": float(_v["maxQ"]),
            "sweep": _sweep,
            "tangent": _tangent,
            "sweepOpt": _sweep_opt,
            "sweepGhost": _sweep_ghost,
        },
        width=440,
        height=330,
    )

    if _sol["feasible"]:
        _dz_txt = f" ({_t['delta']}: {_sol['obj'] - _sol0['obj']:+.2f})" if _changed and _sol0["feasible"] else ""
        _con_st = _t["bind"] if abs(_sol["content"] - _v["minC"]) < 1e-4 else _t["slack"]
        _imp_st = _t["bind"] if abs(_sol["impurity"] - _v["maxQ"]) < 1e-4 else _t["slack"]
        _readout = "\n".join([
            _t["feasible_hdr"].format(a=_sol["x"][0], b=_sol["x"][1], c=_sol["x"][2]),
            _t["cost_line"].format(obj=_sol["obj"], delta=_dz_txt),
            "",
            _t["tbl_hdr"],
            "|---|---:|---:|---|---|",
            f"| {_t['row_con']} | {_sol['content']:.2f} kg | ≥ {_v['minC']:.1f} kg | {_t['sp_con'].format(v=_sol['price_content'])} | {_con_st} |",
            f"| {_t['row_imp']} | {_sol['impurity']:.2f} kg | ≤ {_v['maxQ']:.1f} kg | {_t['sp_imp'].format(v=_sol['price_impurity'])} | {_imp_st} |",
        ])
    else:
        _readout = f"{_t['infeasible_title']}\n\n{_t['infeasible_body'].format(min_c=_v['minC'], max_q=_v['maxQ'])}"

    _charts = mo.hstack(
        [
            mo.vstack([mo.md(f"**{_t['map_title']}**"), _map_plot], gap=0.25),
            mo.vstack([mo.md(f"**{_t['sweep_title']}**"), _sweep_plot], gap=0.25),
        ],
        align="start",
        gap=1.2,
    )
    mo.vstack([_charts, mo.md(_readout)], gap=0.75)
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
