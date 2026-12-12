# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 22 interactive WASM demo: shadow-price validity ranges and bottleneck handover on the bumping-line kit."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import marimo as mo
    import numpy as np
    from scipy.optimize import linprog
    from wigglystuff import FormulaDAG, ObservablePlot

    TOL = 1e-7
    CHECK_TOL = 1e-2
    LOT_SIZE_WAFERS = 25
    PKG_WAFER = 1473
    PKG_PANEL = 5929
    PANEL_RATIO = PKG_PANEL / PKG_WAFER
    PER_PACKAGE = ("EXP", "INS")

    PRODUCTS = ("CUP", "SNB", "RDL2")
    PROFIT = np.array([110.0, 100.0, 200.0], dtype=float)
    ORDERS = np.array([12.0, 8.0, 7.0], dtype=float)

    TOOL_GROUPS = [
        {"id": "SPT", "tools": 2, "batch": 1, "mtbf": 60.0, "mttr": 4.0, "setup": None,
         "pm": [{"every_kWh": 1500.0, "use_kWh_per_wafer": 0.2, "dur": 480.0}]},
        {"id": "CTR", "tools": 2, "batch": 1, "mtbf": 80.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 168.0, "dur": 120.0}]},
        {"id": "EXP", "tools": 2, "batch": 1, "mtbf": 100.0, "mttr": 3.0, "setup": (15.0, 0.5),
         "pm": [{"every_h": 336.0, "dur": 240.0}]},
        {"id": "DEV", "tools": 2, "batch": 1, "mtbf": 120.0, "mttr": 1.5, "setup": None,
         "pm": [{"every_h": 168.0, "dur": 60.0}]},
        {"id": "DSC", "tools": 1, "batch": 1, "mtbf": 40.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 168.0, "dur": 180.0}]},
        {"id": "PLB", "tools": 1, "batch": 1, "mtbf": 50.0, "mttr": 3.0, "setup": None,
         "pm": [{"every_wafers": 1500.0, "dur": 240.0}, {"every_wafers": 15000.0, "dur": 720.0}]},
        {"id": "PLR", "tools": 1, "batch": 1, "mtbf": 50.0, "mttr": 3.0, "setup": None,
         "pm": [{"every_wafers": 2500.0, "dur": 240.0}]},
        {"id": "STR", "tools": 1, "batch": 2, "mtbf": 100.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 72.0, "dur": 90.0}]},
        {"id": "ETC", "tools": 1, "batch": 1, "mtbf": 100.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 48.0, "dur": 60.0}]},
        {"id": "PIC", "tools": 1, "batch": 1, "mtbf": 80.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 168.0, "dur": 120.0}]},
        {"id": "CUR", "tools": 1, "batch": 4, "mtbf": 200.0, "mttr": 4.0, "setup": None,
         "pm": [{"every_h": 720.0, "dur": 480.0}]},
        {"id": "RFL", "tools": 1, "batch": 1, "mtbf": 150.0, "mttr": 2.0, "setup": None,
         "pm": [{"every_h": 336.0, "dur": 120.0}]},
        {"id": "INS", "tools": 1, "batch": 1, "mtbf": 100.0, "mttr": 1.0, "setup": None,
         "pm": [{"every_h": 336.0, "dur": 60.0}]},
    ]
    GROUP_IDS = [g["id"] for g in TOOL_GROUPS]
    GROUP_MAP = {g["id"]: g for g in TOOL_GROUPS}

    OPERATIONS = {
        "ubm_sputter": ("SPT", 75.0),
        "seed_sputter": ("SPT", 60.0),
        "pr_coat": ("CTR", 60.0),
        "pr_expose": ("EXP", 50.0),
        "pr_develop": ("DEV", 40.0),
        "descum": ("DSC", 30.0),
        "plate_cu_ni_snag": ("PLB", 66.0),
        "plate_ni_snag": ("PLB", 54.0),
        "plate_rdl_cu": ("PLR", 50.0),
        "pr_strip": ("STR", 45.0),
        "ubm_etch": ("ETC", 35.0),
        "seed_etch": ("ETC", 30.0),
        "pi_coat": ("PIC", 55.0),
        "pi_expose": ("EXP", 40.0),
        "pi_develop": ("DEV", 35.0),
        "pi_cure": ("CUR", 300.0),
        "reflow": ("RFL", 30.0),
        "inspect": ("INS", 45.0),
    }

    ROUTES = {
        "CUP": [
            "ubm_sputter", "pr_coat", "pr_expose", "pr_develop", "descum",
            "plate_cu_ni_snag", "pr_strip", "ubm_etch", "reflow", "inspect",
        ],
        "SNB": [
            "ubm_sputter", "pr_coat", "pr_expose", "pr_develop", "descum",
            "plate_ni_snag", "pr_strip", "ubm_etch", "reflow", "inspect",
        ],
        "RDL2": [
            "pi_coat", "pi_expose", "pi_develop", "pi_cure",
            "seed_sputter", "pr_coat", "pr_expose", "pr_develop", "descum", "plate_rdl_cu", "pr_strip", "seed_etch",
            "pi_coat", "pi_expose", "pi_develop", "pi_cure",
            "seed_sputter", "pr_coat", "pr_expose", "pr_develop", "descum", "plate_rdl_cu", "pr_strip", "seed_etch",
            "pi_coat", "pi_expose", "pi_develop", "pi_cure",
            "ubm_sputter", "pr_coat", "pr_expose", "pr_develop", "descum", "plate_ni_snag", "pr_strip", "ubm_etch",
            "reflow", "inspect",
        ],
    }

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def lp_data(ratio: float = 1.0):
        """Build 13x3 hours-per-lot matrix H and daily available hours cap from the synthetic bumping-line kit."""
        H = np.zeros((len(GROUP_IDS), len(PRODUCTS)), dtype=float)
        for j, prod in enumerate(PRODUCTS):
            for op in ROUTES[prod]:
                gid, mean_min = OPERATIONS[op]
                i, gg = GROUP_IDS.index(gid), GROUP_MAP[gid]
                proc = mean_min / gg["batch"]
                setup = gg["setup"][0] * gg["setup"][1] if gg["setup"] else 0.0
                counted_pm = 0.0
                for item in gg["pm"]:
                    if "every_wafers" in item:
                        counted_pm += LOT_SIZE_WAFERS / item["every_wafers"] * item["dur"]
                    elif "every_kWh" in item:
                        counted_pm += LOT_SIZE_WAFERS * item["use_kWh_per_wafer"] / item["every_kWh"] * item["dur"]
                scale = 1.0 if gid in PER_PACKAGE else 1.0 / ratio
                H[i, j] += proc * scale + setup / ratio + counted_pm
        cap = np.zeros(len(GROUP_IDS), dtype=float)
        hours_pm = np.zeros(len(GROUP_IDS), dtype=float)
        for i, gg in enumerate(TOOL_GROUPS):
            avail = gg["mtbf"] / (gg["mtbf"] + gg["mttr"])
            hours_pm[i] = sum(gg["tools"] * 24.0 / it["every_h"] * it["dur"] for it in gg["pm"] if "every_h" in it)
            cap[i] = gg["tools"] * 1440.0 * avail - hours_pm[i]
        return H / 60.0, cap / 60.0, hours_pm / 60.0

    def solve_lp(H: np.ndarray, cap: np.ndarray):
        """Solve max PROFIT . x s.t. H x <= cap, 0 <= x <= ORDERS via HiGHS in SciPy."""
        res = linprog(-PROFIT, A_ub=H, b_ub=cap, bounds=[(0.0, u) for u in ORDERS], method="highs")
        if res.status != 0:
            raise ValueError(f"LP solver did not reach optimum (status {res.status})")
        x = np.where(np.abs(res.x) < 1e-12, 0.0, res.x)
        duals = np.where(np.abs(res.ineqlin.marginals) < 1e-12, 0.0, -res.ineqlin.marginals)
        return float(-res.fun), x, duals

    def _numerical_range(H: np.ndarray, cap: np.ndarray, row_idx: int, z0: float, y0: float):
        """Fallback bracket search when basis is degenerate or square check does not hold."""
        def slope_ok(delta: float) -> bool:
            if cap[row_idx] + delta < 0.0:
                return False
            c2 = cap.copy()
            c2[row_idx] += delta
            z2, _, _ = solve_lp(H, c2)
            return abs((z2 - z0) - y0 * delta) <= 1e-4 * (1.0 + abs(delta))

        def search(sign: float, limit: float) -> float:
            step, cur = 0.25 * sign, 0.0
            while abs(cur + step) <= limit and slope_ok(cur + step):
                cur += step
            if abs(cur + step) > limit:
                return float("inf") if sign > 0 else -cap[row_idx]
            lo, hi = cur, cur + step
            for _ in range(28):
                mid = 0.5 * (lo + hi)
                if slope_ok(mid):
                    lo = mid
                else:
                    hi = mid
            return lo

        t_lo = search(-1.0, cap[row_idx])
        t_hi = search(1.0, 40.0)
        return cap[row_idx] + t_lo, (float("inf") if np.isinf(t_hi) else cap[row_idx] + t_hi), None, None

    def rhs_range_for_row(H: np.ndarray, cap: np.ndarray, row_idx: int):
        """Compute [c_lo, c_hi] where row_idx's shadow price stays valid, plus limiting causes."""
        z0, x, duals = solve_lp(H, cap)
        y0 = float(duals[row_idx])
        used = H @ x
        if y0 <= 1e-7:
            return float(used[row_idx]), float("inf"), ("slack", row_idx, "zero"), None

        m, n = H.shape
        binding = [i for i in range(m) if duals[i] > 1e-7]
        basic = [j for j in range(n) if 1e-7 < x[j] < ORDERS[j] - 1e-7]
        if len(basic) != len(binding):
            return _numerical_range(H, cap, row_idx, z0, y0)

        slack_rows = [i for i in range(m) if i not in binding]
        at_ceiling = [j for j in range(n) if x[j] >= ORDERS[j] - 1e-7]
        mat = np.zeros((m, m), dtype=float)
        mat[:, :len(basic)] = H[:, basic]
        for k, i in enumerate(slack_rows):
            mat[i, len(basic) + k] = 1.0
        if abs(np.linalg.det(mat)) < 1e-10:
            return _numerical_range(H, cap, row_idx, z0, y0)

        rhs_vec = cap - (H[:, at_ceiling] @ ORDERS[at_ceiling] if at_ceiling else 0.0)
        u0 = np.linalg.solve(mat, rhs_vec)
        upper = np.array([ORDERS[j] for j in basic] + [np.inf] * len(slack_rows), dtype=float)
        labels = [("product", j) for j in basic] + [("slack", i) for i in slack_rows]
        d = np.linalg.solve(mat, np.eye(m)[row_idx])

        t_hi, t_lo = np.inf, -np.inf
        why_hi = why_lo = None
        for k in range(m):
            if d[k] > 1e-12:
                hi = (upper[k] - u0[k]) / d[k]
                lo = -u0[k] / d[k]
                if hi < t_hi:
                    t_hi, why_hi = hi, (labels[k][0], labels[k][1], "ceiling")
                if lo > t_lo:
                    t_lo, why_lo = lo, (labels[k][0], labels[k][1], "zero")
            elif d[k] < -1e-12:
                hi = -u0[k] / d[k]
                lo = (upper[k] - u0[k]) / d[k]
                if hi < t_hi:
                    t_hi, why_hi = hi, (labels[k][0], labels[k][1], "zero")
                if lo > t_lo:
                    t_lo, why_lo = lo, (labels[k][0], labels[k][1], "ceiling")
        return float(cap[row_idx] + t_lo), float(cap[row_idx] + t_hi), why_lo, why_hi

    def sweep_profit_curve(H: np.ndarray, cap_base: np.ndarray, row_idx: int, c_min: float, c_max: float, pivots: list[float]):
        """Evaluate piecewise-linear concave profit curve z*(c) across [c_min, c_max] including exact kinks."""
        grid = np.linspace(c_min, c_max, 56)
        pts = sorted({round(float(v), 6) for v in list(grid) + [p for p in pivots if np.isfinite(p) and c_min <= p <= c_max]})
        rows = []
        for c_val in pts:
            c2 = cap_base.copy()
            c2[row_idx] = c_val
            z_val, _, _ = solve_lp(H, c2)
            rows.append({"c": float(c_val), "z": float(z_val)})
        return rows

    def verify_baseline() -> None:
        """Guard that inline kit data reproduces Card 22 wafer & panel baselines in output.txt."""
        H_w, cap_w, _ = lp_data(1.0)
        z_w, x_w, y_w = solve_lp(H_w, cap_w)
        assert abs(z_w - 2811.87) < CHECK_TOL
        assert np.allclose(x_w, [7.49, 8.0, 5.94], atol=CHECK_TOL)
        plb_i, exp_i = GROUP_IDS.index("PLB"), GROUP_IDS.index("EXP")
        assert abs(y_w[plb_i] - 73.01) < CHECK_TOL and abs(y_w[exp_i] - 24.37) < CHECK_TOL
        plb_lo, plb_hi, _, _ = rhs_range_for_row(H_w, cap_w, plb_i)
        exp_lo, exp_hi, _, _ = rhs_range_for_row(H_w, cap_w, exp_i)
        assert abs(plb_lo - 21.19) < CHECK_TOL and abs(plb_hi - 27.18) < CHECK_TOL
        assert abs(exp_lo - 21.87) < CHECK_TOL and abs(exp_hi - 47.20) < CHECK_TOL

        H_p, cap_p, _ = lp_data(PANEL_RATIO)
        z_p, x_p, y_p = solve_lp(H_p, cap_p)
        assert abs(z_p - 3346.66) < CHECK_TOL
        assert np.allclose(x_p, [12.0, 8.0, 6.13], atol=CHECK_TOL)
        assert abs(y_p[exp_i] - 42.68) < CHECK_TOL and abs(y_p[plb_i]) < 1e-6
        p_exp_lo, p_exp_hi, _, _ = rhs_range_for_row(H_p, cap_p, exp_i)
        assert abs(p_exp_lo - 17.29) < CHECK_TOL and abs(p_exp_hi - 50.09) < CHECK_TOL

    verify_baseline()

    def describe_limit(cause, lang: str) -> str:
        """Translate a basis-limit tuple into Korean or English."""
        if cause is None:
            return "상한 없음 (∞)" if lang == "ko" else "unbounded (∞)"
        kind, idx, bound = cause
        if kind == "product":
            name = PRODUCTS[idx]
            if lang == "ko":
                return f"{name} 생산이 {'주문 상한' if bound == 'ceiling' else '0'}에 도달"
            return f"{name} hits {'order ceiling' if bound == 'ceiling' else '0'}"
        gid = GROUP_IDS[idx]
        if lang == "ko":
            return f"{gid} 여유가 0이 되어 새 병목으로 전환"
        return f"{gid} slack hits 0 (becomes binding)"

    COPY = {
        "ko": {
            "title": "# 카드 22. Shadow Price 유효 범위와 병목 이동 (범핑 라인 키트)",
            "intro": (
                "위 수식 DAG의 `MTBF`, `MTTR`, `PM`, 또는 시간 변화량(`t`)을 드래그해 보세요. "
                "**유효 범위 안에서만** shadow price 직선 예측($z_{\\text{lin}}$)과 실제 최적 이익($z^*$)이 일치하고, "
                "범위를 넘어서면 다른 설비군이 병목이 되어 기울기가 꺾입니다. *(가상 키트 수치)*"
            ),
            "line_lbl": "라인 형태",
            "group_lbl": "탐색 설비군",
            "dag_labels": {
                "avail": "설비 가동률",
                "cap0": "기준 가용 시간 (h/일)",
                "cap": "조정 가용 시간 (h/일)",
                "z_lin": "shadow price 직선 예측",
                "z_actual": "실제 LP 재풀이 이익",
            },
            "param_labels": {"mtbf": "MTBF (h)", "mttr": "MTTR (h)", "pmh": "PM 시간 (h/일)", "delta": "증감 t (h/일)"},
            "notes": {
                "lin": "기준점 $(c_0, z_0)$에서 shadow price $y_0$로 그은 접선입니다",
                "opt": "모든 제약 아래 다시 푼 실제 최대 이익(오목 조각선형)입니다",
            },
            "curve_title": "이익 반응 곡선: 직선 예측(점선) vs 실제 최적(실선)",
            "util_title": "13개 설비군 가동률 (%)",
            "axis_c": "{g} 가용 시간 (h/일)",
            "axis_z": "일일 최대 이익",
            "axis_u": "가동률 (%)",
            "in_range": "유효 범위 안 (예측 오차 0)",
            "out_range": "유효 범위 밖 (병목 전환)",
            "readout": (
                "### 현재 상태 (`{mode}` · `{grp}`)\n"
                "- **생산 계획 (lots/일):** CUP `{cup:.2f}` / 12, SNB `{snb:.2f}` / 8, RDL2 `{rdl2:.2f}` / 7 (합계 `{tot:.2f}`)\n"
                "- **이익:** 실제 $z^*$ = **`{z:.2f}`** vs 직선 예측 $z_{{\\text{{lin}}}}$ = `{zlin:.2f}` (과대예측 `{err:+.2f}`, **{status}**)\n"
                "- **기준점 $c_0 = {c0:.2f}$ h/일에서의 shadow price $y_0 = {y0:.2f}$ /h**, 유효 범위 **`[{lo_s}, {hi_s}]`** h/일\n"
                "  - 하한({lo_s}): {why_lo}\n"
                "  - 상한({hi_s}): {why_hi}\n"
                "- **현재 병목 설비군:** {binding_str}"
            ),
            "no_binding": "없음 (모든 주문 충족)",
            "footer": "출처: `or-cards` [examples/22-shadow-price-ranges](https://github.com/ie-on-ai/or-cards/tree/main/examples/22-shadow-price-ranges) (`kits/bumping-line`, `VERIFY.md`) · 합성 데이터 · SciPy HiGHS(WASM) 실행.",
        },
        "en": {
            "title": "# Card 22. Shadow-Price Validity Ranges & Bottleneck Handover",
            "intro": (
                "Drag `MTBF`, `MTTR`, `PM`, or `t` inside the FormulaDAG. **Only inside the shaded validity range** "
                "does linear extrapolation ($z_{\\text{lin}}$) match the re-solved optimum ($z^*$); beyond either end, "
                "another tool group or order ceiling takes over. *(Synthetic kit numbers)*"
            ),
            "line_lbl": "Line mode",
            "group_lbl": "Probe group",
            "dag_labels": {
                "avail": "Availability",
                "cap0": "Baseline hours (h/day)",
                "cap": "Adjusted hours (h/day)",
                "z_lin": "Linear tangent prediction",
                "z_actual": "Actual re-solved profit",
            },
            "param_labels": {"mtbf": "MTBF (h)", "mttr": "MTTR (h)", "pmh": "PM hours (h/d)", "delta": "Shift t (h/d)"},
            "notes": {
                "lin": "Tangent line from $(c_0, z_0)$ with slope equal to shadow price $y_0$",
                "opt": "True concave piecewise-linear optimum solved over all 13 tool groups",
            },
            "curve_title": "Profit Response: Linear Tangent (dashed) vs True Optimum (solid)",
            "util_title": "13 Tool-Group Utilization (%)",
            "axis_c": "{g} available hours (h/day)",
            "axis_z": "Daily profit",
            "axis_u": "Utilization (%)",
            "in_range": "Inside validity range (error 0)",
            "out_range": "Outside validity range (regime shift)",
            "readout": (
                "### Live Readout (`{mode}` · `{grp}`)\n"
                "- **Plan (lots/day):** CUP `{cup:.2f}` / 12, SNB `{snb:.2f}` / 8, RDL2 `{rdl2:.2f}` / 7 (total `{tot:.2f}`)\n"
                "- **Profit:** true $z^*$ = **`{z:.2f}`** vs linear $z_{{\\text{{lin}}}}$ = `{zlin:.2f}` (over-estimate `{err:+.2f}`, **{status}**)\n"
                "- **At $c_0 = {c0:.2f}$ h/day:** shadow price $y_0 = {y0:.2f}$ /h, valid over **`[{lo_s}, {hi_s}]`** h/day\n"
                "  - Lower end ({lo_s}): {why_lo}\n"
                "  - Upper end ({hi_s}): {why_hi}\n"
                "- **Active binding groups at $c(t)$:** {binding_str}"
            ),
            "no_binding": "none (all orders met)",
            "footer": "Source: `or-cards` [examples/22-shadow-price-ranges](https://github.com/ie-on-ai/or-cards/tree/main/examples/22-shadow-price-ranges) (`kits/bumping-line`, `VERIFY.md`) · synthetic data · runs in-browser via SciPy HiGHS (WASM).",
        },
    }


@app.cell(hide_code=True)
def _():
    lang = mo.ui.radio(options={"한국어": "ko", "English": "en"}, value="한국어", inline=True)
    line_mode = mo.ui.radio(
        options={"Wafer 300 mm (r = 1.0)": "wafer", "Panel 515×510 mm (r = 4.025)": "panel"},
        value="Wafer 300 mm (r = 1.0)",
        inline=True,
    )
    probe_group = mo.ui.radio(
        options={"PLB (Bump plating)": "PLB", "EXP (Stepper)": "EXP"},
        value="PLB (Bump plating)",
        inline=True,
    )
    mo.hstack([lang, line_mode, probe_group], justify="space-between", align="center", wrap=True)
    return lang, line_mode, probe_group


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    mo.md(f"{_t['title']}\n\n{_t['intro']}")
    return


@app.cell(hide_code=True)
def _(lang, line_mode, probe_group):
    _t = COPY[lang.value]
    _ratio = 1.0 if line_mode.value == "wafer" else PANEL_RATIO
    _H, _cap_base, _hours_pm = lp_data(_ratio)
    _gid = probe_group.value
    _row = GROUP_IDS.index(_gid)
    _gg = GROUP_MAP[_gid]
    _tools = _gg["tools"]

    def _solve_at(c_val: float, cap_ref: float | None = None):
        _c = _cap_base.copy()
        _c[_row] = float(cap_ref if cap_ref is not None else c_val)
        return solve_lp(_H, _c)

    def _lin_eval(cap: float, cap0: float) -> float:
        _z0, _, _y = _solve_at(cap0, cap_ref=cap0)
        return _z0 + float(_y[_row]) * (cap - cap0)

    _delta_bounds = (-16.0, 10.0) if _gid == "PLB" else (-32.0, 10.0)
    _pm_def = float(_hours_pm[_row])
    _theme = "dark" if mo.app_meta().theme == "dark" else "light"

    dag = mo.ui.anywidget(
        FormulaDAG(
            {
                "avail": {
                    "tex": r"a = \frac{\tangle{mtbf}}{\tangle{mtbf} + \tangle{mttr}}",
                    "label": _t["dag_labels"]["avail"],
                    "digits": 4,
                    "color": HANJI["blue"],
                    "fn": lambda mtbf, mttr: mtbf / (mtbf + mttr),
                },
                "cap0": {
                    "tex": rf"c_0 = {_tools} \cdot 24 \cdot \use{{avail}} - \tangle{{pmh}}",
                    "label": _t["dag_labels"]["cap0"],
                    "digits": 2,
                    "color": HANJI["amber"],
                    "fn": lambda avail, pmh: max(0.5, _tools * 24.0 * avail - pmh),
                },
                "cap": {
                    "tex": r"c(t) = \use{cap0} + \tangle{delta}",
                    "label": _t["dag_labels"]["cap"],
                    "digits": 2,
                    "color": HANJI["amber"],
                    "fn": lambda cap0, delta: max(0.5, cap0 + delta),
                },
                "z_lin": {
                    "tex": r"z_{\text{lin}} = \note{lin}{z_0(c_0) + y_0(c_0)\,(\use{cap} - \use{cap0})}",
                    "label": _t["dag_labels"]["z_lin"],
                    "digits": 2,
                    "row": 3,
                    "color": HANJI["plum"],
                    "fn": _lin_eval,
                },
                "z_actual": {
                    "tex": r"z^* = \note{opt}{\max_{H x \le \use{cap}} p^\top x}",
                    "label": _t["dag_labels"]["z_actual"],
                    "digits": 2,
                    "row": 3,
                    "color": HANJI["pine"],
                    "fn": lambda cap: _solve_at(cap)[0],
                },
            },
            parameters={
                "mtbf": {
                    "value": _gg["mtbf"], "min_value": 10.0, "max_value": 250.0, "step": 1.0,
                    "digits": 1, "display": "symbol", "symbol": r"\mathrm{MTBF}",
                    "label": _t["param_labels"]["mtbf"], "color": HANJI["blue"],
                },
                "mttr": {
                    "value": _gg["mttr"], "min_value": 0.5, "max_value": 20.0, "step": 0.5,
                    "digits": 1, "display": "symbol", "symbol": r"\mathrm{MTTR}",
                    "label": _t["param_labels"]["mttr"], "color": HANJI["blue"],
                },
                "pmh": {
                    "value": round(_pm_def, 3), "min_value": 0.0, "max_value": 8.0, "step": 0.1,
                    "digits": 2, "display": "symbol", "symbol": r"\mathrm{PM}_h",
                    "label": _t["param_labels"]["pmh"], "color": HANJI["amber"],
                },
                "delta": {
                    "value": 0.0, "min_value": _delta_bounds[0], "max_value": _delta_bounds[1], "step": 0.25,
                    "digits": 2, "display": "number", "symbol": "t",
                    "label": _t["param_labels"]["delta"], "color": HANJI["pine"],
                },
            },
            notes={
                "lin": {"text": _t["notes"]["lin"], "side": "bottom", "color": HANJI["plum"]},
                "opt": {"text": _t["notes"]["opt"], "side": "bottom", "color": HANJI["pine"]},
            },
            theme=_theme,
        )
    )
    dag
    return (dag,)


@app.cell(hide_code=True)
def _(dag, lang, line_mode, probe_group):
    _t = COPY[lang.value]
    _ratio = 1.0 if line_mode.value == "wafer" else PANEL_RATIO
    _H, _cap_base, _ = lp_data(_ratio)
    _gid = probe_group.value
    _row = GROUP_IDS.index(_gid)

    _outs = dag.outputs
    _couts = dag.committed_outputs
    _c0 = float(_outs.get("cap0") or _cap_base[_row])
    _c_cur = float(_outs.get("cap") or _c0)
    _z_cur = float(_outs.get("z_actual") or 0.0)
    _z_lin = float(_outs.get("z_lin") or _z_cur)

    _cap0_vec = _cap_base.copy()
    _cap0_vec[_row] = _c0
    _z0, _, _y0_vec = solve_lp(_H, _cap0_vec)
    _y0 = float(_y0_vec[_row])
    _c_lo, _c_hi, _why_lo, _why_hi = rhs_range_for_row(_H, _cap0_vec, _row)

    _cap_cur_vec = _cap_base.copy()
    _cap_cur_vec[_row] = _c_cur
    _z_chk, _x_cur, _duals_cur = solve_lp(_H, _cap_cur_vec)

    _default_span = (8.0, 34.0) if _gid == "PLB" else (14.0, 56.0)
    _c_min = min(_default_span[0], _c_cur - 2.0, (_c_lo - 3.0 if np.isfinite(_c_lo) else _c0 - 8.0))
    _c_min = max(0.5, _c_min)
    _c_max = max(_default_span[1], _c_cur + 2.0, (_c_hi + 3.0 if np.isfinite(_c_hi) else _c0 + 8.0))

    _curve = sweep_profit_curve(_H, _cap_base, _row, _c_min, _c_max, [_c_lo, _c0, _c_cur, _c_hi])
    _tangent = [
        {"c": float(_c_min), "z": float(_z0 + _y0 * (_c_min - _c0))},
        {"c": float(_c_max), "z": float(_z0 + _y0 * (_c_max - _c0))},
    ]

    _band_lo = max(_c_min, _c_lo if np.isfinite(_c_lo) else _c_min)
    _band_hi = min(_c_max, _c_hi if np.isfinite(_c_hi) else _c_max)
    _band = [{"x1": float(_band_lo), "x2": float(_band_hi)}] if _band_hi > _band_lo else []

    _in_rng = (_c_cur >= _c_lo - 1e-4) and (_c_cur <= _c_hi + 1e-4 if np.isfinite(_c_hi) else True)
    _cur_pt = [{"c": _c_cur, "z": _z_chk, "in_range": _in_rng}]
    _ghost_pt = (
        [{"c": float(_couts["cap"]), "z": float(_couts["z_actual"])}]
        if _couts.get("cap") is not None and abs(float(_couts["cap"]) - _c_cur) > 1e-6
        else []
    )
    _kink_rules = [{"c": float(_c0), "label": "c₀"}]
    if np.isfinite(_c_lo):
        _kink_rules.append({"c": float(_c_lo), "label": f"{_c_lo:.2f}"})
    if np.isfinite(_c_hi):
        _kink_rules.append({"c": float(_c_hi), "label": f"{_c_hi:.2f}"})

    _z_vals = [p["z"] for p in _curve]
    _z_pad = max(60.0, 0.08 * (max(_z_vals) - min(_z_vals) + 1.0))
    _z_dom = [max(0.0, min(_z_vals) - _z_pad), max(_z_vals) + _z_pad]

    _curve_plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 56,
            marginBottom: 42,
            marginTop: 26,
            marginRight: 20,
            x: { domain: [cMin, cMax], grid: true, label: axisC },
            y: { domain: zDom, grid: true, label: axisZ },
            marks: [
                Plot.rect(band, { x1: "x1", x2: "x2", y1: zDom[0], y2: zDom[1], fill: pick("pine"), fillOpacity: 0.11 }),
                Plot.ruleX(kinkRules, { x: "c", stroke: pick("muted"), strokeDasharray: "3,3", strokeOpacity: 0.7 }),
                Plot.text(kinkRules, { x: "c", y: zDom[1], text: "label", dy: -8, fill: pick("muted"), fontSize: 10.5 }),
                Plot.line(tangent, { x: "c", y: "z", stroke: pick("plum"), strokeDasharray: "6,4", strokeWidth: 2, clip: true }),
                Plot.line(curve, { x: "c", y: "z", stroke: pick("pine"), strokeWidth: 2.6 }),
                Plot.dot(ghostPt, { x: "c", y: "z", r: 5.5, stroke: pick("muted"), fill: "none", strokeWidth: 1.8 }),
                Plot.dot(curPt, { x: "c", y: "z", r: 6.5, fill: (d) => pick(d.in_range ? "pine" : "amber"), stroke: "white", strokeWidth: 1.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": mo.app_meta().theme == "dark",
            "cMin": float(_c_min),
            "cMax": float(_c_max),
            "zDom": [float(_z_dom[0]), float(_z_dom[1])],
            "axisC": _t["axis_c"].format(g=_gid),
            "axisZ": _t["axis_z"],
            "band": _band,
            "kinkRules": _kink_rules,
            "tangent": _tangent,
            "curve": _curve,
            "ghostPt": _ghost_pt,
            "curPt": _cur_pt,
        },
        width=500,
        height=330,
    )

    _used_cur = _H @ _x_cur
    _util_rows = []
    for _i, _g in enumerate(GROUP_IDS):
        _pct = 100.0 * float(_used_cur[_i] / _cap_cur_vec[_i])
        _is_bind = _duals_cur[_i] > 1e-6 or _pct >= 99.9
        _color_key = "amber" if _is_bind else ("pine" if _g == _gid else "blue")
        _util_rows.append({
            "group": _g,
            "pct": round(min(_pct, 105.0), 1),
            "label": f"{_pct:.1f}%",
            "ck": _color_key,
        })

    _util_plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 44,
            marginRight: 44,
            marginBottom: 38,
            marginTop: 18,
            x: { domain: [0, 112], grid: true, label: axisU },
            y: { domain: order, label: null },
            marks: [
                Plot.barX(rows, { y: "group", x: "pct", fill: (d) => pick(d.ck), rx: 2 }),
                Plot.ruleX([100], { stroke: pick("amber"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                Plot.text(rows, { y: "group", x: "pct", text: "label", dx: 4, textAnchor: "start", fill: pick("ink"), fontSize: 10.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": mo.app_meta().theme == "dark",
            "rows": _util_rows,
            "order": GROUP_IDS,
            "axisU": _t["axis_u"],
        },
        width=400,
        height=330,
    )

    _lo_s = f"{_c_lo:.2f}" if np.isfinite(_c_lo) else "-∞"
    _hi_s = f"{_c_hi:.2f}" if np.isfinite(_c_hi) else "∞"
    _bind_parts = [f"`{GROUP_IDS[_i]}` ({_duals_cur[_i]:.2f}/h)" for _i in range(len(GROUP_IDS)) if _duals_cur[_i] > 1e-6]
    _binding_str = ", ".join(_bind_parts) if _bind_parts else _t["no_binding"]
    _readout_md = _t["readout"].format(
        mode=line_mode.value,
        grp=_gid,
        cup=_x_cur[0],
        snb=_x_cur[1],
        rdl2=_x_cur[2],
        tot=float(np.sum(_x_cur)),
        z=_z_chk,
        zlin=_z_lin,
        err=_z_lin - _z_chk,
        status=_t["in_range"] if _in_rng else _t["out_range"],
        c0=_c0,
        y0=_y0,
        lo_s=_lo_s,
        hi_s=_hi_s,
        why_lo=describe_limit(_why_lo, lang.value),
        why_hi=describe_limit(_why_hi, lang.value),
        binding_str=_binding_str,
    )

    _charts = mo.hstack(
        [
            mo.vstack([mo.md(f"**{_t['curve_title']}**"), _curve_plot], gap=0.25),
            mo.vstack([mo.md(f"**{_t['util_title']}**"), _util_plot], gap=0.25),
        ],
        align="start",
        gap=1.2,
        widths=[0.56, 0.44],
    )
    mo.vstack([_charts, mo.md(_readout_md)], gap=0.75)
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
