# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 1 interactive WASM demo: 2-product LP plane, shadow prices, Dantzig walk, and whole-unit gap."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    from itertools import combinations

    import marimo as mo
    import numpy as np
    from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    from wigglystuff import ObservablePlot, PlaySlider, TangleLatex

    HOURS = np.array([[2.0, 1.0], [1.0, 2.0], [3.0, 1.0]], dtype=float)
    DEFAULT_PROFIT = np.array([40.0, 30.0], dtype=float)
    DEFAULT_CAP = np.array([100.0, 80.0, 90.0], dtype=float)
    VIEW_MAX = 75.0
    TOL = 1e-6

    HANJI = {
        "g1": {"light": "#23438E", "dark": "#5C8CFF"},
        "g2": {"light": "#C25609", "dark": "#FEA413"},
        "g3": {"light": "#147A68", "dark": "#5ED5BD"},
        "obj": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def solve_plane_lp(profit: np.ndarray, cap: np.ndarray):
        """Solve max profit . x s.t. HOURS x <= cap, x >= 0 via HiGHS in SciPy."""
        res = linprog(-profit, A_ub=HOURS, b_ub=cap, method="highs")
        if res.status != 0:
            raise ValueError(f"LP solver did not reach optimum (status {res.status})")
        x = np.where(np.abs(res.x) < 1e-12, 0.0, res.x)
        duals = np.where(np.abs(res.ineqlin.marginals) < 1e-12, 0.0, -res.ineqlin.marginals)
        return x, float(-res.fun), duals, HOURS @ x

    def solve_plane_ip(profit: np.ndarray, cap: np.ndarray):
        """Solve whole-unit (integer) product mix via HiGHS MILP in SciPy."""
        res = milp(
            c=-profit,
            integrality=np.array([1, 1]),
            constraints=LinearConstraint(HOURS, -np.inf, cap),
            bounds=Bounds(0.0, np.inf),
        )
        if res.status != 0:
            raise ValueError(f"MILP solver did not reach optimum (status {res.status})")
        x = np.rint(res.x).astype(int)
        return x, float(profit @ x)

    def feasible_corners(cap: np.ndarray) -> list[np.ndarray]:
        """Return vertices of the 2D feasible polygon ordered counter-clockwise."""
        rows = np.vstack([HOURS, -np.eye(2)])
        rhs = np.concatenate([cap, [0.0, 0.0]])
        found: list[np.ndarray] = []
        for i, k in combinations(range(len(rows)), 2):
            mat = rows[[i, k]]
            if abs(np.linalg.det(mat)) < 1e-12:
                continue
            pt = np.linalg.solve(mat, rhs[[i, k]])
            if np.all(rows @ pt <= rhs + 1e-9) and not any(np.allclose(pt, q, atol=1e-9) for q in found):
                found.append(np.where(np.abs(pt) < 1e-12, 0.0, pt))
        centre = np.mean(found, axis=0)
        found.sort(key=lambda p: np.arctan2(p[1] - centre[1], p[0] - centre[0]))
        return found

    def dantzig_walk(profit: np.ndarray, cap: np.ndarray) -> list[np.ndarray]:
        """Tableau simplex from (0, 0) using Dantzig's rule (largest reduced profit enters)."""
        m, n = HOURS.shape
        tableau = np.hstack([HOURS, np.eye(m), cap[:, None]])
        z = np.concatenate([-profit, np.zeros(m), [0.0]])
        basis = list(range(n, n + m))

        def current_point() -> np.ndarray:
            return np.array(
                [next((tableau[i, -1] for i in range(m) if basis[i] == j), 0.0) for j in range(n)],
                dtype=float,
            )

        path = [current_point()]
        for _ in range(20):
            j = int(np.argmin(z[:-1]))
            if z[j] >= -1e-12:
                break
            ratios = [tableau[i, -1] / tableau[i, j] if tableau[i, j] > 1e-12 else np.inf for i in range(m)]
            i = int(np.argmin(ratios))
            if not np.isfinite(ratios[i]):
                break
            tableau[i] /= tableau[i, j]
            for k in range(m):
                if k != i:
                    tableau[k] -= tableau[k, j] * tableau[i]
            z -= z[j] * tableau[i]
            basis[i] = j
            path.append(np.where(np.abs(current_point()) < 1e-12, 0.0, current_point()))
        return path

    def clip_line_to_box(a_coef: float, b_coef: float, rhs: float, limit: float = VIEW_MAX):
        """Return two endpoints of a_coef*A + b_coef*B = rhs inside [0, limit]^2, or None."""
        pts: list[tuple[float, float]] = []
        if b_coef > 1e-12:
            for x in (0.0, limit):
                y = (rhs - a_coef * x) / b_coef
                if -1e-9 <= y <= limit + 1e-9:
                    pts.append((x, float(np.clip(y, 0.0, limit))))
        if a_coef > 1e-12:
            for y in (0.0, limit):
                x = (rhs - b_coef * y) / a_coef
                if -1e-9 <= x <= limit + 1e-9:
                    pts.append((float(np.clip(x, 0.0, limit)), y))
        unique: list[tuple[float, float]] = []
        for p in pts:
            if not any(abs(p[0] - q[0]) < 1e-6 and abs(p[1] - q[1]) < 1e-6 for q in unique):
                unique.append(p)
        if len(unique) < 2:
            return None
        return unique[0], unique[1]

    def verify_baseline() -> None:
        """Guard that default parameters match the verified Card 1 plane baseline."""
        x_lp, obj_lp, duals, used = solve_plane_lp(DEFAULT_PROFIT, DEFAULT_CAP)
        assert np.allclose(x_lp, [20.0, 30.0], atol=TOL)
        assert abs(obj_lp - 1700.0) < TOL
        assert np.allclose(duals, [0.0, 10.0, 10.0], atol=TOL)
        assert np.allclose(used, [70.0, 80.0, 90.0], atol=TOL)
        walk = dantzig_walk(DEFAULT_PROFIT, DEFAULT_CAP)
        assert np.allclose(walk, [[0.0, 0.0], [30.0, 0.0], [20.0, 30.0]], atol=TOL)
        ip_seq = [solve_plane_ip(DEFAULT_PROFIT, DEFAULT_CAP + np.array([0.0, float(d), 0.0]))[1] for d in range(6)]
        assert np.allclose(ip_seq, [1700.0, 1700.0, 1700.0, 1720.0, 1720.0, 1750.0], atol=TOL)

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 1. 제품 믹스 평면(LP): 수식 드래그로 보는 shadow price",
            "intro": (
                "수식 안의 색깔 숫자를 **좌우로 드래그**(또는 클릭 후 입력)해 설비군 가용 시간과 이익을 바꿔 보세요. "
                "점선은 드래그 직전 영역이고, 실선은 실시간 최적해입니다. *(교과서식 가상 수치)*"
            ),
            "show_ip": "정수 생산(IP) 격자 비교",
            "show_walk": "Simplex 이동 경로 보기",
            "eq_hint": "수식에서 `40`, `30`, `100`, `80`, `90`을 끌어당겨 보세요 (예: 설비군 2를 `80 → 85`로).",
            "notes": {
                "obj": "개당 이익 $p_A, p_B$ (등이익선 기울기를 결정)",
                "cap": "설비군 가용 시간 $c_1, c_2, c_3$ — 색깔 숫자를 드래그해 각 제약을 옮겨 보세요",
            },
            "g_tags": ["설비군 1", "설비군 2", "설비군 3"],
            "play_label": "Dantzig Simplex 단계",
            "walk_step": "현재 단계",
            "corner": "꼭짓점",
            "profit": "이익",
            "plan": "LP 최적 계획",
            "delta": "변화",
            "group_hdr": "| 설비군 | 사용 / 가용 (h) | 여유 (h) | Shadow price (이익/h) | 상태 |",
            "group_names": ["설비군 1", "설비군 2", "설비군 3"],
            "binding": "병목 (활성)",
            "spare": "여유 있음",
            "ip_title": "### 정수 생산(IP) vs 연속 LP",
            "ip_line": "정수 최적: **A = {a}, B = {b}**, 이익 **{z:.0f}** (연속 LP 대비 차이 **{gap:.2f}**)",
            "ip_note": "설비군 2를 80→85로 올릴 때(기본 계수 기준) 연속 LP는 +10/h로 오르지만 정수 해는 1700→1700→1700→1720→1720→1750으로 계단처럼 오릅니다.",
            "walk_title": "### Dantzig Simplex 경로",
            "axis_a": "제품 A (개)",
            "axis_b": "제품 B (개)",
            "opt_tag": "LP 최적",
            "ip_tag": "IP 최적",
            "footer": "출처: `or-cards` [examples/01-product-mix](https://github.com/ie-on-ai/or-cards/tree/main/examples/01-product-mix) (`plane.py`, `VERIFY.md`) · 합성 데이터 · SciPy HiGHS(WASM) 실행.",
        },
        "en": {
            "title": "# Card 1. Product Mix on a Plane (LP): Drag Equations to See Shadow Prices",
            "intro": (
                "**Drag any colored number** horizontally inside the LP (or click to type). "
                "The dashed outline is your pre-drag polygon; the solid fill updates live. *(Synthetic textbook numbers)*"
            ),
            "show_ip": "Compare whole-unit (IP) grid",
            "show_walk": "Show Dantzig simplex walk",
            "eq_hint": "Try scrubbing `40`, `30`, `100`, `80`, or `90` directly (e.g. pull Group 2 from `80 → 85`).",
            "notes": {
                "obj": "Unit profits $p_A, p_B$ (rotates the dashed iso-profit line)",
                "cap": "Machine hours $c_1, c_2, c_3$ — drag any colored limit to shift its constraint",
            },
            "g_tags": ["Group 1", "Group 2", "Group 3"],
            "play_label": "Dantzig Simplex Step",
            "walk_step": "Active step",
            "corner": "corner",
            "profit": "profit",
            "plan": "Optimal LP plan",
            "delta": "Δ vs prior",
            "group_hdr": "| Machine group | Used / Cap (h) | Spare (h) | Shadow price (/h) | Status |",
            "group_names": ["Group 1", "Group 2", "Group 3"],
            "binding": "Binding",
            "spare": "Spare",
            "ip_title": "### Whole Units (IP) vs Fractional LP",
            "ip_line": "Best integer plan: **A = {a}, B = {b}**, profit **{z:.0f}** (gap vs LP: **{gap:.2f}**)",
            "ip_note": "At baseline coefficients, Group 2 from +0 to +5 h raises LP by +10/h, whereas integer profits step: 1700, 1700, 1700, 1720, 1720, 1750.",
            "walk_title": "### Dantzig Simplex Walk",
            "axis_a": "Product A (units)",
            "axis_b": "Product B (units)",
            "opt_tag": "LP opt",
            "ip_tag": "IP opt",
            "footer": "Source: `or-cards` [examples/01-product-mix](https://github.com/ie-on-ai/or-cards/tree/main/examples/01-product-mix) (`plane.py`, `VERIFY.md`) · synthetic data · runs in-browser via SciPy HiGHS (WASM).",
        },
    }


@app.cell(hide_code=True)
def _():
    lang = mo.ui.radio(options={"한국어": "ko", "English": "en"}, value="한국어", inline=True)
    show_ip = mo.ui.switch(value=False, label="Whole units (IP) / 정수 해 비교")
    show_walk = mo.ui.switch(value=True, label="Simplex walk / 경로 보기")
    mo.hstack([lang, show_walk, show_ip], justify="space-between", align="center", wrap=True)
    return lang, show_ip, show_walk


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    mo.md(f"{_t['title']}\n\n{_t['intro']}")
    return


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    _theme = "dark" if mo.app_meta().theme == "dark" else "light"
    _gt = _t["g_tags"]
    lp_widget = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"\max_{A, B \ge 0}\quad & \note{obj}{\tangle{pA}\, A + \tangle{pB}\, B} \\"
                rf"\text{{s.t.}}\quad & 2 A + B \le \tangle{{c1}} && \text{{({_gt[0]})}} \\"
                rf"& A + 2 B \le \tangle{{c2}} && \text{{({_gt[1]})}} \\"
                rf"& 3 A + B \le \note{{cap}}{{\tangle{{c3}}}} && \text{{({_gt[2]})}}"
                r"\end{aligned}"
            ),
            parameters={
                "pA": {"value": 40, "min_value": 5, "max_value": 100, "step": 1, "digits": 0, "color": HANJI["obj"]},
                "pB": {"value": 30, "min_value": 5, "max_value": 100, "step": 1, "digits": 0, "color": HANJI["obj"]},
                "c1": {"value": 100, "min_value": 20, "max_value": 160, "step": 1, "digits": 0, "color": HANJI["g1"]},
                "c2": {"value": 80, "min_value": 20, "max_value": 140, "step": 1, "digits": 0, "color": HANJI["g2"]},
                "c3": {"value": 90, "min_value": 20, "max_value": 150, "step": 1, "digits": 0, "color": HANJI["g3"]},
            },
            notes={
                "obj": {"text": _t["notes"]["obj"], "side": "top", "color": HANJI["obj"]},
                "cap": {"text": _t["notes"]["cap"], "side": "bottom", "color": HANJI["g3"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    mo.vstack([lp_widget, mo.md(f"<small>{_t['eq_hint']}</small>")], gap=0.35)
    return (lp_widget,)


@app.cell(hide_code=True)
def _(lang, show_walk):
    _t = COPY[lang.value]
    play = mo.ui.anywidget(
        PlaySlider(value=2, min_value=0, max_value=3, step=1, interval_ms=900, loop=False, width=300)
    )
    mo.hstack([mo.md(f"**{_t['play_label']}:**"), play], align="center", gap=1) if show_walk.value else mo.md("")
    return (play,)


@app.cell(hide_code=True)
def _(lang, lp_widget, play, show_ip, show_walk):
    _t = COPY[lang.value]
    _v = lp_widget.values
    _c = lp_widget.committed_values
    _profit = np.array([_v["pA"], _v["pB"]], dtype=float)
    _cap = np.array([_v["c1"], _v["c2"], _v["c3"]], dtype=float)
    _profit0 = np.array([_c["pA"], _c["pB"]], dtype=float)
    _cap0 = np.array([_c["c1"], _c["c2"], _c["c3"]], dtype=float)

    _x, _obj, _duals, _used = solve_plane_lp(_profit, _cap)
    _x0, _obj0, _, _ = solve_plane_lp(_profit0, _cap0)
    _corners = feasible_corners(_cap)
    _corners0 = feasible_corners(_cap0)

    _poly = [{"a": float(p[0]), "b": float(p[1])} for p in (_corners + [_corners[0]])]
    _changed = any(abs(_v[k] - _c[k]) > 1e-9 for k in _v)
    _ghost_poly = [{"a": float(p[0]), "b": float(p[1])} for p in (_corners0 + [_corners0[0]])] if _changed else []
    _ghost_opt = [{"a": float(_x0[0]), "b": float(_x0[1])}] if _changed else []

    _lines = []
    for _idx, _key in enumerate(("g1", "g2", "g3")):
        _seg = clip_line_to_box(HOURS[_idx, 0], HOURS[_idx, 1], _cap[_idx])
        if _seg:
            _lines.append({"x1": _seg[0][0], "y1": _seg[0][1], "x2": _seg[1][0], "y2": _seg[1][1], "key": _key})

    _iso = []
    _iso_seg = clip_line_to_box(_profit[0], _profit[1], _obj)
    if _iso_seg:
        _iso.append({"x1": _iso_seg[0][0], "y1": _iso_seg[0][1], "x2": _iso_seg[1][0], "y2": _iso_seg[1][1]})

    _corner_pts = [
        {"a": float(p[0]), "b": float(p[1]), "label": f"({p[0]:.0f}, {p[1]:.0f})"}
        for p in _corners
    ]
    _opt_pt = [{"a": float(_x[0]), "b": float(_x[1]), "label": f"{_t['opt_tag']} ({_x[0]:.1f}, {_x[1]:.1f})"}]

    _walk = dantzig_walk(_profit, _cap)
    _raw_step = int(round(play.value.get("value", 2))) if isinstance(play.value, dict) else 2
    _step = min(max(_raw_step, 0), len(_walk) - 1)
    _walk_segs = []
    _walk_pts = []
    if show_walk.value:
        for _k in range(_step):
            _walk_segs.append({
                "x1": float(_walk[_k][0]), "y1": float(_walk[_k][1]),
                "x2": float(_walk[_k + 1][0]), "y2": float(_walk[_k + 1][1]),
            })
        for _k in range(_step + 1):
            _walk_pts.append({"a": float(_walk[_k][0]), "b": float(_walk[_k][1]), "step": str(_k)})

    _lattice = []
    _ip_pts = []
    _ip_info = None
    if show_ip.value:
        _x_ip, _obj_ip = solve_plane_ip(_profit, _cap)
        _ip_info = (_x_ip, _obj_ip)
        _max_a = int(min(VIEW_MAX, np.max([p[0] for p in _corners]))) + 1
        _max_b = int(min(VIEW_MAX, np.max([p[1] for p in _corners]))) + 1
        _aa, _bb = np.meshgrid(np.arange(0, _max_a, 2), np.arange(0, _max_b, 2), indexing="ij")
        _pts = np.column_stack([_aa.ravel(), _bb.ravel()])
        _ok = np.all((HOURS @ _pts.T) <= _cap[:, None] + 1e-9, axis=0)
        _lattice = [{"a": int(p[0]), "b": int(p[1])} for p in _pts[_ok]]
        _ip_pts = [{"a": int(_x_ip[0]), "b": int(_x_ip[1]), "label": f"{_t['ip_tag']} ({_x_ip[0]}, {_x_ip[1]})"}]

    _plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 44,
            marginBottom: 40,
            marginTop: 22,
            marginRight: 22,
            x: { domain: [0, viewMax], grid: true, label: axisA },
            y: { domain: [0, viewMax], grid: true, label: axisB },
            marks: [
                Plot.line(ghostPoly, { x: "a", y: "b", stroke: pick("muted"), strokeDasharray: "5,4", strokeWidth: 1.5, strokeOpacity: 0.7 }),
                Plot.line(poly, { x: "a", y: "b", fill: pick("g3"), fillOpacity: 0.13, stroke: pick("ink"), strokeOpacity: 0.35, strokeWidth: 1.2 }),
                Plot.dot(lattice, { x: "a", y: "b", r: 1.8, fill: pick("muted"), fillOpacity: 0.55 }),
                Plot.link(lines, { x1: "x1", y1: "y1", x2: "x2", y2: "y2", stroke: (d) => pick(d.key), strokeWidth: 2, strokeOpacity: 0.88 }),
                Plot.link(iso, { x1: "x1", y1: "y1", x2: "x2", y2: "y2", stroke: pick("obj"), strokeWidth: 2, strokeDasharray: "6,4" }),
                Plot.dot(ghostOpt, { x: "a", y: "b", r: 5, stroke: pick("muted"), fill: "none", strokeWidth: 1.8 }),
                Plot.dot(cornerPts, { x: "a", y: "b", r: 4, fill: pick("ink"), fillOpacity: 0.65 }),
                Plot.link(walkSegs, { x1: "x1", y1: "y1", x2: "x2", y2: "y2", stroke: pick("g2"), strokeWidth: 2.8, markerEnd: "arrow" }),
                Plot.dot(walkPts, { x: "a", y: "b", r: 7.5, fill: pick("g2"), fillOpacity: 0.25, stroke: pick("g2"), strokeWidth: 1.8 }),
                Plot.text(walkPts, { x: "a", y: "b", text: "step", dy: 14, dx: -10, fill: pick("g2"), fontWeight: 700, fontSize: 11 }),
                Plot.dot(ipPts, { x: "a", y: "b", r: 6.5, symbol: "diamond", fill: pick("obj"), stroke: "white", strokeWidth: 1.2 }),
                Plot.dot(optPt, { x: "a", y: "b", r: 6.5, fill: pick("g3"), stroke: "white", strokeWidth: 1.5 }),
                Plot.text(optPt, { x: "a", y: "b", text: "label", dy: -13, fill: pick("g3"), fontWeight: 700, fontSize: 12 }),
                Plot.text(ipPts, { x: "a", y: "b", text: "label", dy: 16, fill: pick("obj"), fontWeight: 700, fontSize: 11.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": mo.app_meta().theme == "dark",
            "viewMax": VIEW_MAX,
            "axisA": _t["axis_a"],
            "axisB": _t["axis_b"],
            "poly": _poly,
            "ghostPoly": _ghost_poly,
            "ghostOpt": _ghost_opt,
            "lines": _lines,
            "iso": _iso,
            "lattice": _lattice,
            "cornerPts": _corner_pts,
            "optPt": _opt_pt,
            "ipPts": _ip_pts,
            "walkSegs": _walk_segs,
            "walkPts": _walk_pts,
        },
        width=480,
        height=430,
    )

    _dz = _obj - _obj0
    _delta_txt = f" ({_t['delta']}: {_dz:+.2f})" if _changed else ""
    _rows = []
    for _i, _name in enumerate(_t["group_names"]):
        _spare = _cap[_i] - _used[_i]
        _status = _t["binding"] if _spare < 1e-4 else _t["spare"]
        _rows.append(
            f"| {_name} | {_used[_i]:.2f} / {_cap[_i]:.1f} | {_spare:.2f} | **{_duals[_i]:.2f}** | {_status} |"
        )

    _summary_md = (
        f"### {_t['plan']}: `A = {_x[0]:.2f}, B = {_x[1]:.2f}`\n"
        f"**{_t['profit'].title()}:** `{_obj:.2f}`{_delta_txt}\n\n"
        f"{_t['group_hdr']}\n|---|---:|---:|---:|---|\n" + "\n".join(_rows)
    )

    if show_walk.value:
        _walk_str = " → ".join(
            f"**({p[0]:.1f}, {p[1]:.1f})**" if _k == _step else f"({p[0]:.1f}, {p[1]:.1f})"
            for _k, p in enumerate(_walk)
        )
        _cur_p = _walk[_step]
        _summary_md += (
            f"\n\n{_t['walk_title']}\n"
            f"{_t['walk_step']} `{_step}/{len(_walk) - 1}`: {_t['corner']} `({_cur_p[0]:.2f}, {_cur_p[1]:.2f})`, "
            f"{_t['profit']} `{float(_profit @ _cur_p):.2f}`\n\n{_walk_str}"
        )

    if show_ip.value and _ip_info is not None:
        _x_ip, _obj_ip = _ip_info
        _summary_md += (
            f"\n\n{_t['ip_title']}\n"
            + _t["ip_line"].format(a=_x_ip[0], b=_x_ip[1], z=_obj_ip, gap=_obj - _obj_ip)
            + f"\n\n<small>{_t['ip_note']}</small>"
        )

    mo.hstack([_plot, mo.md(_summary_md)], align="start", gap=1.5, widths=[0.54, 0.46])
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
