# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 3 interactive WASM demo: lot sizing MIP vs Wagner-Whitin DP, capacity limit, and big-M LP relaxation gap."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    from wigglystuff import ObservablePlot, TangleLatex

    DEMAND = [20, 50, 10, 50, 50, 10, 20, 40]
    T_WEEKS = len(DEMAND)
    DEFAULT_S = 100.0
    DEFAULT_H = 1.0
    DEFAULT_CAP = 90.0
    DEFAULT_BIGM = 1000.0
    TOL = 1e-6

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "crimson": {"light": "#B52B2B", "dark": "#F27979"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def solve_wagner_whitin(demand: list[int], S: float, H: float) -> dict:
        """Exact O(T^2) DP for uncapacitated single-item lot sizing."""
        n = len(demand)
        f = [0.0] * (n + 1)
        choice = [0] * n
        for j in range(n - 1, -1, -1):
            best = None
            for k in range(j + 1, n + 1):
                hold = sum(H * (u - j) * demand[u] for u in range(j, k))
                val = S + hold + f[k]
                if best is None or val < best:
                    best = val
                    choice[j] = k
            f[j] = float(best)
        x = [0.0] * n
        j = 0
        while j < n:
            x[j] = float(sum(demand[j : choice[j]]))
            j = choice[j]
        inv = np.cumsum(np.array(x, float) - np.array(demand, float)).tolist()
        y = [1 if q > 0 else 0 for q in x]
        setup_cost = S * sum(y)
        hold_cost = H * sum(inv)
        return {
            "feasible": True,
            "obj": float(f[0]),
            "x": x,
            "I": inv,
            "y": y,
            "setup_cost": float(setup_cost),
            "hold_cost": float(hold_cost),
            "n_setups": int(sum(y)),
        }

    def _build_lp_matrices(demand: list[int], S: float, H: float, M_vec: list[float]) -> tuple:
        """Variables stacked as [x_0..T-1, I_0..T-1, y_0..T-1] (3T variables)."""
        n = len(demand)
        c = np.concatenate([np.zeros(n), np.full(n, float(H)), np.full(n, float(S))])

        a_eq = np.zeros((n, 3 * n), dtype=float)
        b_eq = np.array(demand, dtype=float)
        for t in range(n):
            a_eq[t, t] = 1.0
            a_eq[t, n + t] = -1.0
            if t > 0:
                a_eq[t, n + t - 1] = 1.0

        a_ub = np.zeros((n, 3 * n), dtype=float)
        b_ub = np.zeros(n, dtype=float)
        for t in range(n):
            a_ub[t, t] = 1.0
            a_ub[t, 2 * n + t] = -float(M_vec[t])

        return c, a_eq, b_eq, a_ub, b_ub

    def solve_lot_mip(demand: list[int], S: float, H: float, cap: float | None = None) -> dict:
        """Solve uncapacitated or capacitated lot sizing as a MILP via SciPy HiGHS."""
        n = len(demand)
        m_vec = [float(cap)] * n if cap is not None else [float(sum(demand[t:])) for t in range(n)]
        c, a_eq, b_eq, a_ub, b_ub = _build_lp_matrices(demand, S, H, m_vec)
        integrality = np.concatenate([np.zeros(2 * n), np.ones(n)])
        ub = np.concatenate([
            np.full(n, float(cap) if cap is not None else np.inf),
            np.full(n, np.inf),
            np.ones(n),
        ])
        res = milp(
            c=c,
            integrality=integrality,
            bounds=Bounds(np.zeros(3 * n), ub),
            constraints=[
                LinearConstraint(a_eq, b_eq, b_eq),
                LinearConstraint(a_ub, -np.inf, b_ub),
            ],
        )
        if res.status != 0:
            return {"feasible": False, "status": int(res.status), "message": res.message}
        sol = np.where(np.abs(res.x) < 1e-9, 0.0, res.x)
        x = [float(v) for v in sol[:n]]
        inv = [float(v) for v in sol[n : 2 * n]]
        y = [int(round(v)) for v in sol[2 * n :]]
        return {
            "feasible": True,
            "obj": float(res.fun),
            "x": x,
            "I": inv,
            "y": y,
            "setup_cost": float(S * sum(y)),
            "hold_cost": float(H * sum(inv)),
            "n_setups": int(sum(y)),
        }

    def solve_lot_lp_relax(
        demand: list[int], S: float, H: float, big_m: float | None = None, cap: float | None = None
    ) -> dict:
        """Solve LP relaxation (0 <= y_t <= 1) with tight M_t or custom loose big_m."""
        n = len(demand)
        if big_m is not None:
            m_vec = [float(big_m)] * n
        elif cap is not None:
            m_vec = [float(min(cap, sum(demand[t:]))) for t in range(n)]
        else:
            m_vec = [float(sum(demand[t:])) for t in range(n)]
        c, a_eq, b_eq, a_ub, b_ub = _build_lp_matrices(demand, S, H, m_vec)
        bounds = [(0.0, float(cap) if (cap is not None and i < n) else (1.0 if i >= 2 * n else None)) for i in range(3 * n)]
        res = linprog(c, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if res.status != 0:
            return {"feasible": False}
        sol = np.where(np.abs(res.x) < 1e-9, 0.0, res.x)
        return {"feasible": True, "obj": float(res.fun), "y": [float(v) for v in sol[2 * n :]]}

    def naive_every_week(demand: list[int], S: float, H: float) -> dict:
        """Lot-for-lot heuristic: produce exactly each week's demand, holding 0 inventory."""
        del H
        y = [1 if d > 0 else 0 for d in demand]
        obj = float(S * sum(y))
        return {"feasible": True, "obj": obj, "x": [float(d) for d in demand], "I": [0.0] * len(demand), "y": y}

    def verify_baseline() -> None:
        """Confirm baseline results match examples/03-lot-sizing/output.txt."""
        ww = solve_wagner_whitin(DEMAND, DEFAULT_S, DEFAULT_H)
        assert abs(ww["obj"] - 480.0) < TOL
        assert np.allclose(ww["x"], [80, 0, 0, 110, 0, 0, 60, 0], atol=TOL)

        mip_u = solve_lot_mip(DEMAND, DEFAULT_S, DEFAULT_H, cap=None)
        assert mip_u["feasible"] and abs(mip_u["obj"] - 480.0) < TOL
        assert np.allclose(mip_u["x"], ww["x"], atol=TOL)

        mip_c = solve_lot_mip(DEMAND, DEFAULT_S, DEFAULT_H, cap=DEFAULT_CAP)
        assert mip_c["feasible"] and abs(mip_c["obj"] - 520.0) < TOL

        nv = naive_every_week(DEMAND, DEFAULT_S, DEFAULT_H)
        assert abs(nv["obj"] - 800.0) < TOL

        lp_tight = solve_lot_lp_relax(DEMAND, DEFAULT_S, DEFAULT_H, big_m=None)
        lp_loose = solve_lot_lp_relax(DEMAND, DEFAULT_S, DEFAULT_H, big_m=DEFAULT_BIGM)
        assert lp_tight["feasible"] and abs(lp_tight["obj"] - 253.992165) < 1e-4
        assert lp_loose["feasible"] and abs(lp_loose["obj"] - 25.0) < TOL

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 3. 로트 사이징(Lot Sizing MIP): 셋업·보관 균형과 Big-M 완화 갭",
            "intro": (
                "수식의 **셋업 비용 $S$**, **주간 보관비 $H$**, **주간 생산 능력 $\\text{{cap}}$**, **느슨한 Big-$M$**을 드래그해 보세요. "
                "큰 로트로 묶어 셋업을 줄이는 효과와, LP 완화에서 **Big-$M$ 크기**가 하한(bound)을 얼마나 무너뜨리는지 바로 확인할 수 있습니다. *(가상 수치)*"
            ),
            "eq_hint": "예: $S$를 `100 → 200`으로 키워 로트가 어떻게 뭉치는지 보거나, `용량 제한 모드`에서 `cap = 90 → 55`로 낮춰 보세요.",
            "notes": {
                "obj": "셋업비(S·y_t)와 재고 보관비(H·I_t)의 균형 최적화",
                "bigm": "Big-M이 클수록 LP 완화가 y_t ≈ x_t/M 로 작아져 하한이 무너짐",
            },
            "mode_lbl": "문제 모드",
            "modes": {
                "무제한 (Wagner-Whitin DP)": "uncap",
                "주간 능력 제한 (x_t ≤ cap · y_t)": "cap",
            },
            "sched_title": "주차별 생산량 x_t · 수요 D_t · 기말 재고 I_t",
            "cost_title": "정책·LP 완화 비용 비교 (하한 vs 최적 vs 매주 생산)",
            "ax_week": "주차 (W1..W8)",
            "ax_qty": "수량 (단위)",
            "ax_cost": "총비용",
            "bars": {
                "prod": "생산 x_t",
                "dem": "수요 D_t",
                "inv": "재고 I_t",
                "loose": "느슨한 Big-M LP",
                "tight": "타이트 M_t LP",
                "opt": "최적 MIP",
                "naive": "매주 생산",
            },
            "hdr_ok": "### 최적 총비용 = `{obj:.1f}`{delta} · 셋업 **`{n_setups}`회** ({weeks})",
            "delta": "이전 대비",
            "line_split": "- **비용 내역:** 셋업 `{setup:.1f}` + 보관 `{hold:.1f}` · 매주 생산(`{naive:.1f}`) 대비 **`{save:.1f}%`** 절감",
            "line_plan": "- **주차별 생산 `x`:** `{x_str}` (기말 재고 `I`: `{i_str}`)",
            "line_lp": "- **LP 완화 하한:** 타이트 $M_t$ = `{tight:.2f}` (갭 `{gap_t:.1f}%`) vs 느슨한 `M={bigM}` = **`{loose:.2f}`** (갭 `{gap_l:.1f}%`)",
            "infeasible": "### 실행불가 (Infeasible): 주간 능력 `cap = {cap:.0f}`으로 누적 수요(`250`)를 맞출 수 없습니다\n\n8주 총수요 `250`(피크 4–5주차 `50+50`)을 감당하려면 `cap`을 높여 주세요.",
            "footer": "출처: `or-cards` [examples/03-lot-sizing](https://github.com/ie-on-ai/or-cards/tree/main/examples/03-lot-sizing) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 3. Lot Sizing (MIP): Setup–Holding Trade-Off & Big-M LP Relaxation Gap",
            "intro": (
                "Drag **setup cost $S$**, **holding cost $H$**, **weekly capacity $\\text{{cap}}$**, and **loose Big-$M$** inside the equation. "
                "Watch batches merge across weeks and see how a loose Big-$M$ collapses the LP lower bound far below the true MIP optimum. *(Synthetic numbers)*"
            ),
            "eq_hint": "Try scrubbing `S` from `100 → 200` to see larger batches, or switch to `Capacitated` mode and lower `cap` from `90 → 55`.",
            "notes": {
                "obj": "Trade-off between setups (S·y_t) and holding stock (H·I_t)",
                "bigm": "Larger Big-M lets LP set y_t = x_t/M ≪ 1, collapsing the lower bound",
            },
            "mode_lbl": "Model mode",
            "modes": {
                "Uncapacitated (Wagner-Whitin DP)": "uncap",
                "Capacitated (x_t ≤ cap · y_t)": "cap",
            },
            "sched_title": "Weekly Production x_t, Demand D_t & Ending Inventory I_t",
            "cost_title": "LP Bounds vs Optimal MIP vs Lot-for-Lot Cost",
            "ax_week": "Week (W1..W8)",
            "ax_qty": "Units",
            "ax_cost": "Total cost",
            "bars": {
                "prod": "Produce x_t",
                "dem": "Demand D_t",
                "inv": "Stock I_t",
                "loose": "Loose Big-M LP",
                "tight": "Tight M_t LP",
                "opt": "Optimal MIP",
                "naive": "Every-week",
            },
            "hdr_ok": "### Optimal Cost = `{obj:.1f}`{delta} · **`{n_setups}`** setups ({weeks})",
            "delta": "Δ vs prior",
            "line_split": "- **Breakdown:** setup `{setup:.1f}` + holding `{hold:.1f}` · **`{save:.1f}%`** cheaper than every-week (`{naive:.1f}`)",
            "line_plan": "- **Weekly production `x`:** `{x_str}` (ending stock `I`: `{i_str}`)",
            "line_lp": "- **LP bounds:** tight $M_t$ = `{tight:.2f}` (gap `{gap_t:.1f}%`) vs loose `M={bigM}` = **`{loose:.2f}`** (gap `{gap_l:.1f}%`)",
            "infeasible": "### Infeasible: capacity `cap = {cap:.0f}` cannot cover cumulative demand (`250` units)\n\nRaise `cap` so accumulated capacity matches cumulative demand through W1–W8.",
            "footer": "Source: `or-cards` [examples/03-lot-sizing](https://github.com/ie-on-ai/or-cards/tree/main/examples/03-lot-sizing) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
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
    _mode_keys = list(_t["modes"].keys())
    mode_btn = mo.ui.radio(options=_t["modes"], value=_mode_keys[0], label=_t["mode_lbl"], inline=True)
    eq = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"\min_{x, I, y}\quad &\note{obj}{\sum_{t=1}^{8}\bigl(\tangle{S}\, y_t + \tangle{H}\, I_t\bigr)} \\"
                r"\text{s.t.}\quad & I_{t-1} + x_t = D_t + I_t, \qquad "
                r"x_t \le \tangle{cap}\, y_t \;\text{ (loose LP } M=\note{bigm}{\tangle{bigM}}\text{)}"
                r"\end{aligned}"
            ),
            parameters={
                "S": {"value": 100, "min_value": 10, "max_value": 260, "step": 5, "digits": 0, "color": HANJI["blue"]},
                "H": {"value": 1.0, "min_value": 0.2, "max_value": 5.0, "step": 0.2, "digits": 1, "color": HANJI["pine"]},
                "cap": {"value": 90, "min_value": 30, "max_value": 250, "step": 5, "digits": 0, "color": HANJI["amber"]},
                "bigM": {"value": 1000, "min_value": 150, "max_value": 2000, "step": 50, "digits": 0, "color": HANJI["plum"]},
            },
            notes={
                "obj": {"text": _t["notes"]["obj"], "side": "top", "color": HANJI["blue"]},
                "bigm": {"text": _t["notes"]["bigm"], "side": "bottom", "color": HANJI["plum"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    mo.vstack([mode_btn, eq, mo.md(f"<small>{_t['eq_hint']}</small>")], gap=0.45)
    return eq, mode_btn


@app.cell(hide_code=True)
def _(eq, lang, mode_btn):
    _t = COPY[lang.value]
    _b = _t["bars"]
    _v = eq.values
    _c = eq.committed_values
    _cap = float(_v["cap"]) if mode_btn.value == "cap" else None
    _cap0 = float(_c["cap"]) if mode_btn.value == "cap" else None

    _S, _H, _bigM = float(_v["S"]), float(_v["H"]), float(_v["bigM"])
    _sol = solve_lot_mip(DEMAND, _S, _H, cap=_cap)
    _sol0 = solve_lot_mip(DEMAND, float(_c["S"]), float(_c["H"]), cap=_cap0)
    _nv = naive_every_week(DEMAND, _S, _H)
    _lp_tight = solve_lot_lp_relax(DEMAND, _S, _H, big_m=None, cap=_cap)
    _lp_loose = solve_lot_lp_relax(DEMAND, _S, _H, big_m=_bigM, cap=_cap)

    _changed = (
        abs(_v["S"] - _c["S"]) > 1e-9
        or abs(_v["H"] - _c["H"]) > 1e-9
        or abs(_v["cap"] - _c["cap"]) > 1e-9
        or abs(_v["bigM"] - _c["bigM"]) > 1e-9
    )

    _bar_rows = []
    _inv_rows = []
    for _idx in range(T_WEEKS):
        _w = f"W{_idx + 1}"
        _bar_rows.append({"w": _w, "kind": _b["dem"], "val": float(DEMAND[_idx]), "ck": "muted"})
        if _sol["feasible"]:
            _bar_rows.append({"w": _w, "kind": _b["prod"], "val": float(_sol["x"][_idx]), "ck": "blue"})
            _inv_rows.append({"w": _w, "inv": float(_sol["I"][_idx])})

    _max_y = max([r["val"] for r in _bar_rows] + [r["inv"] for r in _inv_rows] + [60.0]) * 1.12
    _is_dark = mo.app_meta().theme == "dark"

    _sched_plot = ObservablePlot(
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
            fx: { domain: weeks, label: axWeek },
            x: { axis: null },
            y: { domain: [0, yMax], grid: true, label: axQty },
            marks: [
                Plot.barY(barRows, { fx: "w", x: "kind", y: "val", fill: (d) => pick(d.ck), rx: 2 }),
                Plot.line(invRows, { x: "w", y: "inv", stroke: pick("amber"), strokeWidth: 2.5 }),
                Plot.dot(invRows, { x: "w", y: "inv", r: 4.5, fill: pick("amber"), stroke: "white", strokeWidth: 1.2 }),
                Plot.ruleY([0]),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "weeks": [f"W{i + 1}" for i in range(T_WEEKS)],
            "axWeek": _t["ax_week"],
            "axQty": _t["ax_qty"],
            "yMax": float(_max_y),
            "barRows": _bar_rows,
            "invRows": _inv_rows,
        },
        width=480,
        height=320,
    )

    _cmp_rows = [
        {"name": _b["loose"], "cost": _lp_loose["obj"] if _lp_loose["feasible"] else 0.0, "ck": "plum"},
        {"name": _b["tight"], "cost": _lp_tight["obj"] if _lp_tight["feasible"] else 0.0, "ck": "pine"},
    ]
    if _sol["feasible"]:
        _cmp_rows.append({"name": _b["opt"], "cost": _sol["obj"], "ck": "blue"})
    _cmp_rows.append({"name": _b["naive"], "cost": _nv["obj"], "ck": "muted"})

    _cost_plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 48,
            marginBottom: 44,
            marginTop: 22,
            marginRight: 16,
            x: { domain: names, label: null },
            y: { grid: true, label: axCost },
            marks: [
                Plot.barY(rows, { x: "name", y: "cost", fill: (d) => pick(d.ck), rx: 3 }),
                Plot.text(rows, { x: "name", y: "cost", text: (d) => d.cost.toFixed(0), dy: -9, fill: pick("ink"), fontSize: 11, fontWeight: 600 }),
                Plot.ruleY([0]),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "names": [r["name"] for r in _cmp_rows],
            "axCost": _t["ax_cost"],
            "rows": _cmp_rows,
        },
        width=420,
        height=320,
    )

    if _sol["feasible"]:
        _dz = f" ({_t['delta']}: {_sol['obj'] - _sol0['obj']:+.1f})" if _changed and _sol0["feasible"] else ""
        _weeks_str = ", ".join(f"W{i + 1}" for i, yv in enumerate(_sol["y"]) if yv == 1)
        _save = 100.0 * (1.0 - _sol["obj"] / _nv["obj"]) if _nv["obj"] > 0 else 0.0
        _gap_t = 100.0 * (_sol["obj"] - _lp_tight["obj"]) / _sol["obj"] if (_lp_tight["feasible"] and _sol["obj"] > 0) else 0.0
        _gap_l = 100.0 * (_sol["obj"] - _lp_loose["obj"]) / _sol["obj"] if (_lp_loose["feasible"] and _sol["obj"] > 0) else 0.0
        _x_str = "[" + ", ".join(str(int(round(v))) for v in _sol["x"]) + "]"
        _i_str = "[" + ", ".join(str(int(round(v))) for v in _sol["I"]) + "]"
        _readout = "\n".join([
            _t["hdr_ok"].format(obj=_sol["obj"], delta=_dz, n_setups=_sol["n_setups"], weeks=_weeks_str),
            _t["line_split"].format(setup=_sol["setup_cost"], hold=_sol["hold_cost"], naive=_nv["obj"], save=_save),
            _t["line_plan"].format(x_str=_x_str, i_str=_i_str),
            _t["line_lp"].format(
                tight=_lp_tight["obj"] if _lp_tight["feasible"] else 0.0,
                gap_t=_gap_t,
                bigM=int(round(_bigM)),
                loose=_lp_loose["obj"] if _lp_loose["feasible"] else 0.0,
                gap_l=_gap_l,
            ),
        ])
    else:
        _readout = _t["infeasible"].format(cap=float(_v["cap"]))

    _charts = mo.hstack(
        [
            mo.vstack([mo.md(f"**{_t['sched_title']}**"), _sched_plot], gap=0.25),
            mo.vstack([mo.md(f"**{_t['cost_title']}**"), _cost_plot], gap=0.25),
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
